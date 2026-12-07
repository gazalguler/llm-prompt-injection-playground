import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from day43_benchmark import measure
from day44_compare import compare
from day45_validate import read_report, validate


ROOT = Path(__file__).resolve().parents[1]


def capture(seed=4301):
    def batch(size, workers, serialized):
        return [2_000_000] * size, 100_000_000

    with patch('day43_benchmark.admission_batch', side_effect=batch):
        report = measure(seed, include_mean=True, versioned=True)
    report['bootstrap_seed'] = 4302
    return report


class MeasurementSchemaTests(unittest.TestCase):
    def test_versioned_capture_records_observations(self):
        report = capture()
        self.assertEqual(report['schema_version'], 1)
        self.assertEqual(validate(report), {'mean_ms', 'median_ms', 'p95_ms'})
        for row in report['pairs']:
            for mode in ('direct', 'serialized'):
                self.assertEqual(row[mode], dict(samples=48, mean_ms=2, median_ms=2, p95_ms=2))

    def test_schema_version_protocol_and_units(self):
        for key, bad in [('schema_version', True), ('schema_version', 1.0), ('schema_version', 2),
                         ('protocol', 'delivery'), ('latency_unit', 'ns')]:
            with self.subTest(key=key, value=bad), self.assertRaisesRegex(ValueError, key):
                validate({**capture(), key: bad})

    def test_observed_counts_required_for_each_run(self):
        report = capture()
        run = report['pairs'][-1]['serialized']
        for value in (47, 49, True, 48.0, '48', None):
            run['samples'] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'serialized.*samples'):
                validate(report)
        del run['samples']
        with self.assertRaisesRegex(ValueError, 'serialized.*missing fields.*samples'):
            validate(report)

    def test_duplicate_pair_identity(self):
        report = capture()
        report['pairs'][1] = copy.deepcopy(report['pairs'][0])
        with self.assertRaisesRegex(ValueError, r'pairs\[1\]: duplicate record'):
            validate(report)

    def test_historical_reports_preserve_missing_metadata(self):
        for path in ('day43_pairs.json', 'day44_pairs.json'):
            report = read_report(ROOT / path)
            before = copy.deepcopy(report)
            metrics = validate(report)
            self.assertEqual('mean_ms' in metrics, path == 'day44_pairs.json')
            self.assertEqual(report, before)

    def test_mixed_formats_compare_only_shared_metrics(self):
        old = read_report(ROOT / 'day43_pairs.json')
        current = capture()
        current['environment'] = old['environment'].copy()
        result = compare(old, current)
        self.assertEqual(result['unavailable_between_sessions'], ['mean_ms'])
        self.assertEqual(len(result['between_sessions']), 8)
        self.assertTrue(all(row['current'] == 2 for row in result['between_sessions']))

    def test_compatible_reports_require_matching_environment_and_order(self):
        report = capture()
        with self.assertRaisesRegex(ValueError, 'schedule_seed'):
            compare(report, capture(1))
        other = copy.deepcopy(report)
        other['environment']['python'] += '-other'
        with self.assertRaisesRegex(ValueError, 'environment.python'):
            compare(report, other)

    def test_validator_cli_exit_status_and_diagnostics(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'report.json'
            cmd = [sys.executable, '-B', '-S', str(ROOT / 'day45_validate.py'), str(path)]
            path.write_text(json.dumps(capture()), encoding='utf-8')
            good = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertIn('schema v1, 32 paired records', good.stdout)
            self.assertFalse(good.stderr)
            for raw, message in [('{', 'line 1'), ('{}', 'missing fields'),
                                 ('{"a":1,"a":2}', 'duplicate JSON key'),
                                 ('NaN', 'finite'), ('Infinity', 'finite'), ('-Infinity', 'finite')]:
                path.write_text(raw, encoding='utf-8')
                bad = subprocess.run(cmd, capture_output=True, text=True)
                with self.subTest(raw=raw):
                    self.assertEqual(bad.returncode, 2)
                    self.assertFalse(bad.stdout)
                    self.assertIn(str(path), bad.stderr)
                    self.assertIn(message, bad.stderr)

    def test_finite_extreme_latencies_compare_without_overflow(self):
        report = capture()
        for row in report['pairs']:
            for metric in ('mean_ms', 'median_ms', 'p95_ms'):
                row['direct'][metric] = sys.float_info.max
        result = compare(report, report)
        json.dumps(result, allow_nan=False)
        self.assertTrue(all(row['difference'] == 0 for row in result['between_sessions']))

    def test_latency_range_and_percentile_order(self):
        run_report = capture()
        run = run_report['pairs'][0]['direct']
        for value in (True, -1, float('1e999'), float('nan'), '3', 1.5):
            run['p95_ms'] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'p95'):
                validate(run_report)
