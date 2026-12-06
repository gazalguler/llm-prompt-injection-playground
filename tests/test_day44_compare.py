import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from day44_compare import compare, read_report, validate


ROOT = Path(__file__).resolve().parents[1]


class HistoricalComparisonTests(unittest.TestCase):
    def setUp(self):
        self.old = read_report(ROOT / 'day43_pairs.json')
        self.new = copy.deepcopy(self.old)

    def test_independent_differences_and_optional_mean(self):
        for report, offset in [(self.old, 0), (self.new, 3)]:
            for row in report['pairs']:
                for mode in ('direct', 'serialized'):
                    row[mode]['mean_ms'] = row['pair'] + offset
        result = compare(self.old, self.new)
        means = [r for r in result['between_sessions'] if r['metric'] == 'mean_ms']
        self.assertEqual(len(means), 4)
        for row in means:
            self.assertEqual((row['baseline'], row['current'], row['difference']), (8.5, 11.5, 3))
            self.assertNotIn('ci95', row)

    def test_paired_interval_uses_within_session_differences(self):
        for row in self.new['pairs']:
            row['direct']['p95_ms'] = row['pair'] * 2
            row['serialized']['p95_ms'] = row['pair'] * 2 + 5
        result = compare(self.old, self.new)
        for row in result['within_sessions']:
            if row['metric'] == 'p95_ms' and row['session'] == 'current':
                self.assertEqual(row['ci95'], [5, 5])
                self.assertEqual(row['serialized_minus_direct'], 5)
        historical = next(r for r in result['within_sessions'] if
                          (r['metric'], r['session'], r['workers']) == ('p95_ms', 'baseline', 2))
        self.assertEqual(historical['direction'], 'inconclusive')
        self.assertEqual([round(x, 3) for x in historical['ci95']], [-1.034, 1.167])

    def test_metadata_mismatch(self):
        for key, bad in [('os_version', 'other'), ('timing', 'time.time'),
                         ('architecture', 'other'), ('warmup', 'none'), ('percentile', 'linear'),
                         ('claims_per_run', 24), ('journal_mode', 'wal'), ('busy_timeout_ms', 0)]:
            with self.subTest(key=key):
                report = copy.deepcopy(self.new)
                target = report if key in report else report['environment']
                target[key] = bad
                with self.assertRaisesRegex(ValueError, key):
                    compare(self.old, report)

    def test_schedule_and_sample_counts(self):
        for key, value in [('workers', 9), ('pair', False), ('first', 'other')]:
            with self.subTest(key=key):
                report = copy.deepcopy(self.new)
                report['pairs'][0][key] = value
                with self.assertRaisesRegex(ValueError, 'schedule'):
                    validate(report)
        self.new['pairs'].pop()
        with self.assertRaisesRegex(ValueError, 'scheduled rows'):
            validate(self.new)

    def test_missing_fields_and_units(self):
        for field in ('bootstrap_seed', 'environment', 'pairs'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                validate({k: v for k, v in self.new.items() if k != field})
        measurement = self.new['pairs'][1]['direct']
        measurement['p95_ns'] = measurement.pop('p95_ms')
        with self.assertRaisesRegex(ValueError, 'milliseconds.*p95_ms.*p95_ns'):
            validate(self.new)

    def test_invalid_and_partial_measurements(self):
        values = self.new['pairs'][2]['direct']
        for invalid in (None, True, '2', -1, float('inf'), float('nan')):
            with self.subTest(invalid=invalid):
                values['p95_ms'] = invalid
                with self.assertRaisesRegex(ValueError, 'p95_ms'):
                    validate(self.new)
        values['p95_ms'] = 5
        values['mean_ms'] = 3
        with self.assertRaisesRegex(ValueError, 'mean_ms'):
            validate(self.new)

    def test_cli_rejects_malformed_and_duplicate_json(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.json'
            for content, error in [('{', 'line 1'), ('{"x":0,"x":1}', 'duplicate JSON key')]:
                path.write_text(content, encoding='utf8')
                run = subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'day44_compare.py'),
                                      str(path), str(path)], capture_output=True, text=True)
                self.assertEqual(run.returncode, 2)
                self.assertIn(str(path), run.stderr)
                self.assertIn(error, run.stderr)
                self.assertFalse(run.stdout)

    def test_saved_comparison_cli_is_deterministic(self):
        command = [sys.executable, '-B', '-S', str(ROOT / 'day44_compare.py'),
                   str(ROOT / 'day43_pairs.json'), str(ROOT / 'day44_pairs.json')]
        first = subprocess.check_output(command)
        self.assertEqual(first, subprocess.check_output(command))
        result = json.loads(first)
        self.assertEqual(result['unavailable_between_sessions'], ['mean_ms'])
        self.assertEqual(len(result['between_sessions']), 8)
