from contextlib import closing, redirect_stderr
from io import StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from day40_benchmark import (
    Config, TimedReceiver, benchmark, compare_contention, contention_benchmark,
    hold_writer, main, run_batch, run_contention_batch, summarize, summarize_contention, synthetic_inputs,
)


class BenchmarkTests(unittest.TestCase):
    def test_config_defaults_and_bounds(self):
        self.assertEqual(Config().sizes, (10, 100, 500))
        self.assertEqual(Config().workers, (1, 2, 4))
        for overrides in ({'sizes': ()}, {'sizes': (501,)}, {'sizes': (10, 10)},
                          {'sizes': (4, 5, 6, 7)}, {'sizes': (1,)},
                          {'workers': (3,)}, {'workers': (True,)},
                          {'batches': 6}, {'reliability_size': 21}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                Config(**overrides)

    def test_measurements_use_nearest_rank_and_batch_wall_time(self):
        samples = [value * 1_000_000 for value in range(20, 0, -1)]
        self.assertEqual(summarize(samples, 40_000_000), {
            'samples': 20, 'mean_ms': 10.5, 'median_ms': 10.5,
            'p95_ms': 19, 'operations_per_second': 500,
        })
        self.assertEqual(summarize([1_000_000], 2_000_000)['p95_ms'], 1)
        with self.assertRaises(ValueError):
            summarize([], 1)
        with self.assertRaises(ValueError):
            summarize(samples, 0)

    def test_synthetic_inputs_are_repeatable_with_stable_unique_keys(self):
        state, keys = synthetic_inputs(4)
        self.assertEqual((state, keys), synthetic_inputs(4))
        self.assertEqual(keys, tuple(f'benchmark:{index:04d}' for index in range(4)))
        self.assertEqual((state, keys[:2]), synthetic_inputs(2))

    def test_tiny_matrix_excludes_warmup_and_records_samples(self):
        report = benchmark(Config((2,), (2,), 2, 1))
        self.assertEqual(
            [(item['scenario'], item['workers'], item['samples']) for item in report['results']],
            [('delivery', 2, 4), ('delivery', 1, 2), ('retry', 1, 2),
             ('recovery', 1, 2), ('receiver_lock', 1, 2)],
        )
        for item in report['results']:
            self.assertEqual(item['journal_mode'], {'sender': 'delete', 'receiver': 'delete'})

    def test_temp_databases_cleaned_after_success_and_worker_failure(self):
        with TemporaryDirectory() as parent:
            run_batch(2, 2, 'delivery', temp_root=parent)
            self.assertEqual(list(Path(parent).iterdir()), [])
            with patch('day40_benchmark.deliver', side_effect=RuntimeError('worker failed')):
                with self.assertRaisesRegex(RuntimeError, 'worker failed'):
                    run_batch(2, 2, 'delivery', temp_root=parent)
            self.assertEqual(list(Path(parent).iterdir()), [])

    def test_cli_rejects_invalid_contention_configuration_before_measuring(self):
        for args, message in (
            (['--compare', 'reference.json'], '--compare requires --contention'),
            (['--contention', '--sizes', '2', '--workers', '4'], 'each worker needs'),
        ):
            with self.subTest(args=args), patch('sys.argv', ['benchmark', *args]):
                with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit) as exit_info:
                    main()
                self.assertEqual(exit_info.exception.code, 2)
                self.assertIn(message, errors.getvalue())

    def test_contention_calculations_keep_transaction_and_begin_separate(self):
        samples = [(3_000_000, 1_000_000, False), (5_000_000, 4_000_000, True)]
        self.assertEqual(summarize_contention(samples, 10_000_000), {
            'samples': 2, 'busy': 1, 'attempts_per_second': 200,
            'transaction_mean_ms': 4, 'transaction_median_ms': 4, 'transaction_p95_ms': 5,
            'begin_mean_ms': 2.5, 'begin_median_ms': 2.5, 'begin_p95_ms': 4,
        })

    def test_contention_matrix_excludes_warmup_and_matches_sample_counts(self):
        report = contention_benchmark(Config((4,), (1, 2, 4), 2))
        self.assertEqual(len(report['results']), 12)
        for row in report['results']:
            self.assertEqual(row['samples'], 8)
            self.assertEqual([batch['samples'] for batch in row['batches']], [4, 4])
            self.assertEqual(row['busy'], 8 if row['competing_writer'] else 0)

    def test_receiver_observes_requested_busy_timeout(self):
        original = TimedReceiver._begin_write

        def inspect(receiver, db):
            self.assertEqual(db.execute('PRAGMA busy_timeout').fetchone(), (20,))
            return original(receiver, db)

        with patch.object(TimedReceiver, '_begin_write', inspect):
            samples, _ = run_contention_batch(2, 2, True, 20)
        self.assertEqual([busy for _, _, busy in samples], [True, True])

    def test_writer_rolls_back_on_worker_failure(self):
        with TemporaryDirectory() as parent:
            target = Path(parent) / 'receiver.sqlite'
            with closing(sqlite3.connect(target, timeout=0)) as observer:
                with self.assertRaisesRegex(RuntimeError, 'worker failed'):
                    with hold_writer(target):
                        with self.assertRaisesRegex(sqlite3.OperationalError, 'locked'):
                            observer.execute('BEGIN IMMEDIATE')
                        raise RuntimeError('worker failed')
                observer.execute('BEGIN IMMEDIATE')
                observer.rollback()

    def test_contention_cleans_files_after_success_and_failure(self):
        with TemporaryDirectory() as parent:
            run_contention_batch(2, 2, True, 0, temp_root=parent)
            self.assertEqual(list(Path(parent).iterdir()), [])
            with patch.object(TimedReceiver, 'measure', side_effect=RuntimeError('worker failed')):
                with self.assertRaisesRegex(RuntimeError, 'worker failed'):
                    run_contention_batch(2, 2, True, 0, temp_root=parent)
            self.assertEqual(list(Path(parent).iterdir()), [])

    def test_comparison_reports_slowdowns_without_a_timing_gate(self):
        report = contention_benchmark(Config((1,), (1,), 1))
        changed = {**report, 'results': [
            {**row, 'transaction_p95_ms': row['transaction_p95_ms'] * 2}
            for row in reversed(report['results'])
        ]}
        changes = compare_contention(report, changed)
        self.assertEqual([row['metrics']['transaction_p95_ms']['change_percent']
                          for row in changes], [100] * 4)

    def test_comparison_rejects_incompatible_or_invalid_results(self):
        report = contention_benchmark(Config((1,), (1,), 1))
        first, *remaining = report['results']
        for baseline, message in (
            ({**report, 'protocol': 'other'}, 'must match'),
            ({**report, 'environment': {}}, 'must match'),
            ({**report, 'results': remaining}, 'must match'),
            ({**report, 'results': [first, *report['results']]}, 'unique'),
            ({**report, 'results': [{**first, 'batches': []}, *remaining]}, 'must match'),
            ({**report, 'results': [{**first, 'begin_p95_ms': float('nan')}, *remaining]},
             'invalid measurement'),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                compare_contention(baseline, report)
