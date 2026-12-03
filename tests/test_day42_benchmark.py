from contextlib import closing
import sqlite3
import unittest
from unittest.mock import patch

from day40_benchmark import Config, TimedReceiver
from day42_benchmark import admission_batch, compare


class AdmissionTests(unittest.TestCase):
    def test_both_schedules_commit_all_claims(self):
        report = compare(Config((4,), (1, 4), 2))
        self.assertEqual([(r['workers'], r['admission']) for r in report['results']],
                         [(n, mode) for n in (1, 4) for mode in ('direct', 'serialized')])
        for row in report['results']:
            self.assertEqual(row['samples'], 8)
            self.assertEqual([b['samples'] for b in row['batches']], [4, 4])

    def test_missing_effect_after_reported_success_fails_both_schedules(self):
        original = TimedReceiver.measure

        def lose_effect(receiver, claim, competing_writer):
            original(receiver, claim, competing_writer)
            with closing(sqlite3.connect(receiver.path)) as db, db:
                db.execute('DELETE FROM effects WHERE operation_id=?', (claim.operation_id,))

        with patch.object(TimedReceiver, 'measure', lose_effect):
            for serialized in (False, True):
                with self.subTest(serialized=serialized):
                    with self.assertRaisesRegex(RuntimeError, 'effects differed'):
                        admission_batch(2, 1, serialized)
