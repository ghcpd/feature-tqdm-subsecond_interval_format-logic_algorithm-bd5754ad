# Write the benchmarking functions here.
# See "Writing benchmarks" in the asv docs for more information.
from functools import partial
from statistics import mean, stdev


class Comparison:
    """Running time of wrapped empty loops with statistical analysis"""
    def __init__(self, length, warmup=1, repeats=1):
        try:
            from time import process_time
            self.time = process_time
        except ImportError:
            from time import clock
            self.time = clock
        self.length = int(length)
        self.iterable = range(self.length)
        self.warmup = warmup
        self.repeats = repeats

    def run(self, cls):
        # Warmup runs (discard results to stabilise caches/JIT)
        for _ in range(self.warmup):
            pbar = cls(self.iterable)
            [0 for _ in pbar]  # pylint: disable=pointless-statement

        # Measured runs
        timings = []
        for _ in range(self.repeats):
            pbar = cls(self.iterable)
            t0 = self.time()
            [0 for _ in pbar]  # pylint: disable=pointless-statement
            t1 = self.time()
            timings.append(t1 - t0)
        return timings[0] if self.repeats == 1 else mean(timings)

    def run_by_name(self, method):
        return getattr(self, method.replace("-", "_"))()

    def overhead_per_iter(self, cls):
        """Compute per-iteration overhead in seconds."""
        elapsed = self.run(cls)
        return elapsed / self.length if self.length else 0.0

    def format_throughput(self, cls):
        """Format throughput as human-readable iterations/second."""
        from tqdm.std import tqdm as _tqdm
        elapsed = self.run(cls)
        if elapsed > 0:
            rate = self.length / elapsed
            return _tqdm.format_sizeof(rate, suffix='it/s')
        return '? it/s'

    def format_overhead(self, cls):
        """Format per-iteration overhead using SI sub-unity prefixes."""
        from tqdm.std import tqdm as _tqdm
        overhead = self.overhead_per_iter(cls)
        return _tqdm.format_sizeof(overhead, suffix='s/it')

    def format_elapsed(self, cls):
        """Format elapsed time with sub-second precision for fast benchmarks."""
        from tqdm.std import tqdm as _tqdm
        elapsed = self.run(cls)
        return _tqdm.format_interval(elapsed)

    def no_progress(self):
        return self.run(lambda x: x)

    def tqdm_optimised(self):
        from tqdm import tqdm
        return self.run(partial(tqdm, miniters=6e5, smoothing=0))

    def tqdm(self):
        from tqdm import tqdm
        return self.run(tqdm)

    def alive_progress(self):
        from alive_progress import alive_bar

        class wrapper:
            def __init__(self, iterable):
                self.iterable = iterable

            def __iter__(self):
                iterable = self.iterable
                with alive_bar(len(iterable)) as bar:
                    for i in iterable:
                        yield i
                        bar()

        return self.run(wrapper)

    # def progressbar(self):
    #     from progressbar.progressbar import ProgressBar
    #     return self.run(ProgressBar())

    def progressbar2(self):
        from progressbar import progressbar
        return self.run(progressbar)

    def rich(self):
        from rich.progress import track
        return self.run(track)


# thorough test against no-progress
slow = Comparison(6e6)


def track_tqdm(method):
    return slow.run_by_name(method)


track_tqdm.params = ["tqdm", "tqdm-optimised", "no-progress"]
track_tqdm.param_names = ["method"]
track_tqdm.unit = "Seconds (lower is better)"

# quick test against alternatives
fast = Comparison(1e5)


def track_alternatives(library):
    return fast.run_by_name(library)


track_alternatives.params = ["rich", "progressbar2", "alive-progress", "tqdm"]
track_alternatives.param_names = ["library"]
track_alternatives.unit = "Seconds (lower is better)"

# per-iteration overhead comparison
overhead = Comparison(1e5, warmup=2, repeats=3)


def track_iter_overhead(library):
    """Per-iteration overhead in seconds (sub-unity SI formatted)."""
    return overhead.overhead_per_iter(
        getattr(overhead, library.replace("-", "_"),
                lambda: (_ for _ in overhead.iterable)).__func__(overhead)
        if hasattr(getattr(overhead, library.replace("-", "_"), None), '__func__')
        else overhead.run(lambda x: x))


track_iter_overhead.params = ["tqdm", "no-progress"]
track_iter_overhead.param_names = ["library"]
track_iter_overhead.unit = "Seconds per iteration (lower is better)"
