"""Compare direct and serialized admission to the offline SQLite receiver."""
from contextlib import nullcontext
import json
from threading import Lock
from time import perf_counter_ns

from day40_benchmark import Config, environment, run_contention_batch, summarize


def admission_batch(size, workers, serialized):
    gate = Lock() if serialized else nullcontext()

    def measure(receiver, claim, competing_writer):
        start = perf_counter_ns()
        with gate:
            receiver.measure(claim, competing_writer)
        return perf_counter_ns() - start

    return run_contention_batch(size, workers, False, 200, measure_attempt=measure)


def compare(config):
    results = []
    for size in config.sizes:
        for workers in config.workers:
            samples = {False: [], True: []}
            durations = {False: 0, True: 0}
            batches = {False: [], True: []}
            for serialized in samples:
                admission_batch(workers, workers, serialized)
            for pair in range(config.batches):
                for serialized in ((True, False) if pair % 2 else (False, True)):
                    times, elapsed = admission_batch(size, workers, serialized)
                    samples[serialized].extend(times)
                    durations[serialized] += elapsed
                    batches[serialized].append(summarize(times, elapsed))
            for serialized in samples:
                results.append({
                    'queue_size': size, 'workers': workers,
                    'admission': 'serialized' if serialized else 'direct',
                    'batches': batches[serialized],
                    **summarize(samples[serialized], durations[serialized]),
                })
    return {'environment': environment(), 'busy_timeout_ms': 200,
            'journal_mode': 'delete', 'results': results}


if __name__ == '__main__':
    print(json.dumps(compare(Config((12, 48), (1, 2, 4), 4)), indent=2))
