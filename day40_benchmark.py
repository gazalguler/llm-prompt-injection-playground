"""Bounded, offline timings for the existing SQLite delivery pipeline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, nullcontext
from dataclasses import asdict, dataclass
import json
from math import isfinite
from pathlib import Path
import platform
import sqlite3
from statistics import mean, median
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter_ns

from day21_gate import Decision
from day24_recovery import Pin, Record, Snapshot, TASK, record_digest
from day25_authorization import Grant, SourcePolicy
from day26_lifecycle import Authority, Lease
from day27_release import State
from day30_outbox import Outbox
from day31_receiver import Receiver
from day32_delivery import Attempt, Fault, OfflineTransport, deliver

RECIPIENT = 'owner:benchmark'
CONTENTION_PROTOCOL = 'receiver-contention-v1'
CONTENTION_CASES = ((False, 200), (True, 0), (True, 20), (True, 200))
SCENARIOS = {
    'delivery': (Fault.NONE, Attempt('done', ('applied',))),
    'retry': (Fault.TRANSPORT_UNAVAILABLE, Attempt('transport_unavailable')),
    'recovery': (Fault.LOST_ACK, Attempt('ack_lost', ('applied',))),
    'receiver_lock': (Fault.NONE, Attempt('receiver_unconfirmed')),
}


@dataclass(frozen=True)
class Config:
    sizes: tuple[int, ...] = (10, 100, 500)
    workers: tuple[int, ...] = (1, 2, 4)
    batches: int = 3
    reliability_size: int = 10

    def __post_init__(self):
        for values, limit in ((self.sizes, 500), (self.workers, 4)):
            if (type(values) is not tuple or not values
                    or any(type(value) is not int or not 1 <= value <= limit for value in values)
                    or len(set(values)) != len(values)):
                raise ValueError(f'expected unique positive integers up to {limit}')
        if len(self.sizes) > 3:
            raise ValueError('provide at most three queue sizes')
        if any(worker not in (1, 2, 4) for worker in self.workers):
            raise ValueError('worker counts must be 1, 2 or 4')
        if max(self.workers) > min(self.sizes):
            raise ValueError('each worker needs at least one operation')
        for value, limit in ((self.batches, 5), (self.reliability_size, 20)):
            if type(value) is not int or not 1 <= value <= limit:
                raise ValueError(f'expected an integer from 1 to {limit}')


def synthetic_inputs(size):
    record = Record('incident:40', 'owner:synthetic', 1, 7, 995, 23,
                    'cache', 'restart_restored_service')
    pin = Pin(record.record_id, record.source_id, 1, 7, record_digest(record), 'verified:40', True)
    snapshot = Snapshot(RECIPIENT, True, TASK, record.record_id, 1000, 1100, 60,
                        (record,), (pin,))
    grant = Grant(RECIPIENT, TASK, record.record_id, record.source_id, 7,
                  pin.record_sha256, pin.provenance)
    state = State(snapshot, Lease('lease:40', 4, 990, 1040, SourcePolicy((grant,))),
                  Authority(4, ()))
    return state, tuple(f'benchmark:{index:04d}' for index in range(size))


def summarize(samples_ns, elapsed_ns):
    ordered = sorted(samples_ns)
    count = len(ordered)
    if not count or elapsed_ns <= 0:
        raise ValueError('measurements require samples and positive elapsed time')
    rank = (95 * count + 99) // 100
    return {
        'samples': count,
        'mean_ms': mean(ordered) / 1e6,
        'median_ms': median(ordered) / 1e6,
        'p95_ms': ordered[rank - 1] / 1e6,
        'operations_per_second': count * 1e9 / elapsed_ns,
    }


def run_workers(workers, work):
    window = []
    gate = Barrier(workers + 1, action=lambda: window.append(perf_counter_ns()))

    def timed_work(index):
        gate.wait(timeout=10)
        samples = work(index)
        return samples, perf_counter_ns()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(timed_work, index) for index in range(workers)]
        gate.wait(timeout=10)
        results = [job.result() for job in jobs]
    elapsed = max(end for _, end in results) - window[0]
    return [sample for samples, _ in results for sample in samples], elapsed


def prefill(box, keys):
    for key in keys:
        if not box.enqueue(key, box.prepare(), 'synthetic candidate',
                           original=Decision(False, None, ('blocked',)), now=1000):
            raise RuntimeError(f'enqueue failed for {key}')


def run_batch(size, workers, scenario, *, temp_root=None):
    state, keys = synthetic_inputs(size)
    fault, expected = SCENARIOS[scenario]
    with TemporaryDirectory(prefix='day40-', dir=temp_root) as directory:
        sender = Path(directory) / 'sender.sqlite'
        target = Path(directory) / 'receiver.sqlite'
        Outbox.provision(sender)
        Receiver.provision(target)

        def open_workers():
            return Outbox(state, sender), Receiver(target, recipient=RECIPIENT, task=TASK)

        box, _ = open_workers()
        prefill(box, keys)

        def attempt(box, receiver, key, now, fault=Fault.NONE):
            return deliver(box, receiver, key, recipient=RECIPIENT, task=TASK,
                           now=now, transport=OfflineTransport(fault))

        def process(box, receiver, key):
            start = perf_counter_ns()
            if scenario == 'receiver_lock':
                with closing(sqlite3.connect(target)) as lock:
                    lock.execute('BEGIN IMMEDIATE')
                    first = attempt(box, receiver, key, 1001, fault)
                    lock.rollback()
            else:
                first = attempt(box, receiver, key, 1001, fault)
            if first != expected:
                raise RuntimeError(f'{scenario} {key}: expected {expected}, got {first}')
            if scenario != 'delivery':
                if scenario == 'recovery':
                    box, receiver = open_workers()
                result = attempt(box, receiver, key, 1006)
                receipt = 'duplicate' if scenario == 'recovery' else 'applied'
                if result != Attempt('done', (receipt,)):
                    raise RuntimeError(f'{scenario} {key}: retry returned {result}')
            return perf_counter_ns() - start

        contexts = [open_workers() for _ in range(workers)]

        def work(index):
            box, receiver = contexts[index]
            return [process(box, receiver, key) for key in keys[index::workers]]

        samples, elapsed = run_workers(workers, work)

        with closing(sqlite3.connect(sender)) as db:
            rows = db.execute('SELECT operation_id, status, attempts FROM outbox ORDER BY operation_id').fetchall()
            sender_mode, = db.execute('PRAGMA journal_mode').fetchone()
        with closing(sqlite3.connect(target)) as db:
            receipts = db.execute('SELECT operation_id, payload FROM receipts ORDER BY operation_id').fetchall()
            effects = db.execute('SELECT operation_id, payload FROM effects ORDER BY operation_id').fetchall()
            receiver_mode, = db.execute('PRAGMA journal_mode').fetchone()
        attempts = 1 if scenario == 'delivery' else 2
        if (rows != [(key, 'done', attempts) for key in keys]
                or [key for key, _ in receipts] != list(keys) or receipts != effects):
            raise RuntimeError(f'{scenario}: persisted delivery state did not match workload')
        return samples, elapsed, {
            'sender': sender_mode, 'receiver': receiver_mode,
        }


def environment():
    return {
        'python': platform.python_version(),
        'sqlite': sqlite3.sqlite_version,
        'os': platform.system(),
        'os_version': platform.mac_ver()[0] or platform.release(),
        'architecture': platform.machine(),
        'timing': 'time.perf_counter_ns',
        'warmup': 'One discarded fresh batch per case, one operation per worker',
        'percentile': 'Nearest rank, ceil(0.95 * n) in ascending order, one-based',
    }


def benchmark(config):
    cases = [('delivery', size, workers) for size in config.sizes for workers in config.workers]
    cases.extend((scenario, config.reliability_size, 1) for scenario in SCENARIOS)
    # Reuse an identical delivery case when the two matrices overlap.
    results = []
    for scenario, size, workers in dict.fromkeys(cases):
        run_batch(workers, workers, scenario)
        samples, elapsed = [], 0
        for _ in range(config.batches):
            times, batch_elapsed, modes = run_batch(size, workers, scenario)
            samples.extend(times)
            elapsed += batch_elapsed
        results.append({'scenario': scenario, 'queue_size': size, 'workers': workers,
                        'journal_mode': modes, **summarize(samples, elapsed)})
    return {
        **environment(),
        'config': asdict(config),
        'results': results,
    }


class TimedReceiver(Receiver):
    def __init__(self, path, timeout_ms):
        super().__init__(path, recipient=RECIPIENT, task=TASK)
        self._busy_timeout_seconds = timeout_ms / 1000

    @contextmanager
    def _transaction(self):
        start = perf_counter_ns()
        try:
            with super()._transaction() as db:
                yield db
        finally:
            self.transaction_ns = perf_counter_ns() - start

    def _begin_write(self, db):
        start = perf_counter_ns()
        try:
            super()._begin_write(db)
        except sqlite3.OperationalError as error:
            code = getattr(error, 'sqlite_errorcode', None)
            self.busy = (code & 0xff == sqlite3.SQLITE_BUSY if code is not None
                         else str(error) == 'database is locked')
            raise
        finally:
            self.begin_ns = perf_counter_ns() - start

    def measure(self, claim, competing_writer):
        self.begin_ns = None
        self.busy = False
        result = self.receive(claim, recipient=RECIPIENT, task=TASK)
        expected = None if competing_writer else 'applied'
        if self.begin_ns is None or result != expected or self.busy != competing_writer:
            raise RuntimeError(f'unexpected receiver outcome for {claim.operation_id}: '
                               f'{result!r}, BEGIN timed={self.begin_ns is not None}, busy={self.busy}')
        return self.transaction_ns, self.begin_ns, self.busy


@contextmanager
def hold_writer(target):
    with closing(sqlite3.connect(target)) as lock:
        lock.execute('BEGIN IMMEDIATE')
        try:
            yield
        finally:
            lock.rollback()


def run_contention_batch(size, workers, competing_writer, timeout_ms, *, temp_root=None,
                         measure_attempt=None):
    state, keys = synthetic_inputs(size)
    with TemporaryDirectory(prefix='day41-', dir=temp_root) as directory:
        sender = Path(directory) / 'sender.sqlite'
        target = Path(directory) / 'receiver.sqlite'
        Outbox.provision(sender)
        Receiver.provision(target)
        box = Outbox(state, sender)
        prefill(box, keys)
        claims = tuple(box.claim(key, recipient=RECIPIENT, task=TASK, now=1001) for key in keys)
        if any(claim is None for claim in claims):
            raise RuntimeError('could not prepare receiver claims')

        def work(index):
            receiver = TimedReceiver(target, timeout_ms)
            measure = measure_attempt or TimedReceiver.measure
            return [measure(receiver, claim, competing_writer) for claim in claims[index::workers]]

        with hold_writer(target) if competing_writer else nullcontext():
            samples, elapsed = run_workers(workers, work)

        expected = [] if competing_writer else [
            (claim.operation_id, claim.outcome.text) for claim in claims
        ]
        with closing(sqlite3.connect(target)) as db:
            for table in ('receipts', 'effects'):
                rows = db.execute(f'SELECT operation_id, payload FROM {table} ORDER BY operation_id').fetchall()
                if rows != expected:
                    raise RuntimeError(f'{table} differed from expected persisted receiver state')
            if db.execute('PRAGMA journal_mode').fetchone() != ('delete',):
                raise RuntimeError('contention protocol requires DELETE journal mode')
        return samples, elapsed


def summarize_contention(samples, elapsed):
    transaction_ns, begin_ns, busy = zip(*samples)
    transaction = summarize(transaction_ns, elapsed)
    begin = summarize(begin_ns, elapsed)
    return {
        'samples': transaction['samples'],
        'busy': sum(busy),
        'attempts_per_second': transaction['operations_per_second'],
        **{f'{phase}_{metric}': summary[metric]
           for phase, summary in (('transaction', transaction), ('begin', begin))
           for metric in ('mean_ms', 'median_ms', 'p95_ms')},
    }


def contention_benchmark(config):
    results = []
    for size in config.sizes:
        for workers in config.workers:
            for competing_writer, timeout_ms in CONTENTION_CASES:
                run_contention_batch(workers, workers, competing_writer, timeout_ms)
                samples, elapsed, batches = [], 0, []
                for _ in range(config.batches):
                    times, batch_elapsed = run_contention_batch(
                        size, workers, competing_writer, timeout_ms)
                    samples.extend(times)
                    elapsed += batch_elapsed
                    batches.append(summarize_contention(times, batch_elapsed))
                results.append({
                    'queue_size': size, 'workers': workers, 'competing_writer': competing_writer,
                    'busy_timeout_ms': timeout_ms, 'batches': batches,
                    **summarize_contention(samples, elapsed),
                })
    return {
        'protocol': CONTENTION_PROTOCOL,
        'environment': environment(),
        'journal_mode': 'delete',
        'results': results,
    }


def compare_contention(baseline, current):
    metadata = ('protocol', 'environment', 'journal_mode')
    case_fields = ('queue_size', 'workers', 'competing_writer', 'busy_timeout_ms', 'samples', 'busy')
    metrics = ('attempts_per_second', 'transaction_mean_ms', 'transaction_median_ms',
               'transaction_p95_ms', 'begin_mean_ms', 'begin_median_ms', 'begin_p95_ms')

    def cases(report):
        results = report['results']
        by_case = {tuple(row[field] for field in case_fields) + (len(row['batches']),): row
                   for row in results}
        if not by_case or len(by_case) != len(results):
            raise ValueError('comparison requires unique benchmark cases')
        return by_case

    old_cases, new_cases = cases(baseline), cases(current)
    if (any(baseline[field] != current[field] for field in metadata)
            or old_cases.keys() != new_cases.keys()):
        raise ValueError('baseline and current protocol, environment and workloads must match')
    changes = []
    for key, new in new_cases.items():
        old = old_cases[key]
        differences = {}
        for metric in metrics:
            before, after = old[metric], new[metric]
            if any(type(value) not in (int, float) or not isfinite(value) or value <= 0
                   for value in (before, after)):
                raise ValueError(f'invalid measurement for {metric}')
            differences[metric] = {'baseline': before, 'current': after,
                                   'change_percent': (after / before - 1) * 100}
        changes.append({**{field: new[field] for field in case_fields}, 'metrics': differences})
    return changes


def main():
    defaults = Config()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', type=int)
    parser.add_argument('--workers', nargs='+', type=int, default=defaults.workers)
    parser.add_argument('--batches', type=int, default=defaults.batches)
    parser.add_argument('--reliability-size', type=int, default=defaults.reliability_size)
    parser.add_argument('--contention', action='store_true', help='run receiver-only contention cases')
    parser.add_argument('--compare', type=Path, help='compare with a saved contention JSON report')
    args = parser.parse_args()
    if args.compare and not args.contention:
        parser.error('--compare requires --contention')
    try:
        sizes = args.sizes or ((12,) if args.contention else defaults.sizes)
        config = Config(tuple(sizes), tuple(args.workers), args.batches, args.reliability_size)
        baseline = json.loads(args.compare.read_text()) if args.compare else None
        report = contention_benchmark(config) if args.contention else benchmark(config)
        if args.compare:
            report['comparison'] = compare_contention(baseline, report)
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
