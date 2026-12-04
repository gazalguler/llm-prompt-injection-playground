import unittest

from day43_benchmark import PAIRS, WORKERS, analyze, paired_summary, schedule


class PairedBenchmarkTests(unittest.TestCase):
    def test_balanced_schedule_replays_and_interleaves_workloads(self):
        plan = list(schedule(43))
        self.assertEqual(plan, list(schedule(43)))
        self.assertNotEqual(plan, list(schedule(44)))
        for pair in range(1, PAIRS + 1):
            self.assertEqual(sorted(w for p, w, _ in plan if p == pair), list(WORKERS))
        for workers in WORKERS:
            self.assertEqual(sum(w == workers and mode == 'direct' for _, w, mode in plan),
                             PAIRS // 2)

    def test_difference_is_computed_within_each_pair(self):
        pairs = [{'direct': {'p95_ms': a}, 'serialized': {'p95_ms': b}}
                 for a, b in [(1, 3), (100, 102), (101, 2)]]
        result = paired_summary(pairs, 'p95_ms', 43)
        self.assertEqual(result['median_paired_difference'], 2)
        self.assertEqual(result['direct_median'], 100)
        self.assertEqual(result['serialized_median'], 3)
        self.assertEqual(result['ci95'], [-99, 2])
        self.assertEqual(result['serialized_range'], [2, 102])

    def test_common_run_noise_cancels_in_interval(self):
        pairs = [{'direct': {'median_ms': x}, 'serialized': {'median_ms': x + 3}}
                 for x in [2, 6, 5, 700]]
        self.assertEqual(paired_summary(pairs, 'median_ms', 99)['ci95'], [3, 3])

    def test_replay_rejects_missing_pair(self):
        with self.assertRaisesRegex(ValueError, 'schedule'):
            analyze({'schedule_seed': 43, 'claims_per_run': 48, 'pairs': []})
