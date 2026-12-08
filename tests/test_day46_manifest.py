import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from day46_manifest import create, verify
from tests.test_day45_validate import ROOT, capture


class BenchmarkManifestTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / 'session.json'
        self.raw = json.dumps(capture()).encode() + b'\r\n'
        self.path.write_bytes(self.raw)
        self.manifest = create(self.root, [self.path.name])
        self.record = self.manifest['files'][0]

    def test_versioned_record_uses_exact_bytes(self):
        self.assertEqual(self.record['sha256'], hashlib.sha256(self.raw).hexdigest())
        fields = self.record['metadata']
        self.assertEqual(fields['schema_version'], 1)
        self.assertEqual(fields['bootstrap_seed'], 4302)
        self.assertEqual(fields['environment'], json.loads(self.raw)['environment'])
        verify(self.root, self.manifest)

    def test_whitespace_tampering(self):
        self.path.write_bytes(self.raw.rstrip())
        with self.assertRaisesRegex(ValueError, 'session.json: SHA-256 mismatch'):
            verify(self.root, self.manifest)

    def test_missing_report(self):
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, 'session.json: missing file'):
            verify(self.root, self.manifest)

    def test_incorrect_and_malformed_digests(self):
        for digest, reason in [('0' * 64, 'mismatch'), (True, 'hexadecimal'), ('abc', 'hexadecimal')]:
            self.record['sha256'] = digest
            with self.subTest(digest=digest), self.assertRaisesRegex(ValueError, reason):
                verify(self.root, self.manifest)

    def test_metadata_compared_with_json_types(self):
        fields = self.record['metadata']
        for key, value in [('schema_version', True), ('claims_per_run', 48.0),
                           ('environment', {**fields['environment'], 'os': 'other'})]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'metadata.' + key):
                verify(self.root, {**self.manifest, 'files': [
                    {**self.record, 'metadata': {**fields, key: value}}]})

    def test_legacy_evidence_has_unknown_schema_and_revision(self):
        self.path.write_bytes((ROOT / 'day43_pairs.json').read_bytes())
        manifest = create(self.root, [self.path.name])
        record = manifest['files'][0]
        self.assertIsNone(record['data_git_revision'])
        self.assertIsNone(record['metadata']['schema_version'])
        self.assertNotIn('protocol', record['metadata'])
        self.assertNotIn('mean_ms', record['metadata']['metrics'])
        verify(self.root, manifest)

    def test_git_revision_tracks_blob_at_path(self):
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args]).strip().decode()
        git('init', '-q')
        nested = self.root / 'data'
        nested.mkdir()
        self.path.rename(nested / self.path.name)
        git('add', 'data/session.json')
        git('-c', 'user.name=Test', '-c', 'user.email=test@localhost',
            '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture')
        manifest = create(nested, [self.path.name])
        record = manifest['files'][0]
        self.assertEqual(record['data_git_revision'], git('rev-parse', 'HEAD'))
        verify(nested, manifest)
        for bad in [False, 'HEAD', git('rev-parse', 'HEAD:data/session.json'), '1' * 40]:
            record['data_git_revision'] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'data_git_revision'):
                verify(nested, manifest)
        (nested / self.path.name).write_bytes(self.raw + b' ')
        self.assertIsNone(create(nested, [self.path.name])['files'][0]['data_git_revision'])

    def test_unsafe_paths_in_both_commands(self):
        (self.root / 'link.json').symlink_to(self.path)
        (self.root / 'dir').symlink_to(self.root, target_is_directory=True)
        for name in ['../session.json', '/session.json', './session.json', 'x//session.json',
                     'x\\session.json', 'C:/session.json', 'NUL.json', 'link.json', 'dir/session.json']:
            self.record['path'] = name
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, 'unsafe path'):
                    create(self.root, [name])
                with self.assertRaisesRegex(ValueError, 'unsafe path'):
                    verify(self.root, self.manifest)

    def test_manifest_structure_and_duplicate_paths(self):
        for manifest, reason in [([], 'expected an object'), ({}, 'missing fields'),
                                 ({**self.manifest, 'manifest_version': True}, 'expected integer'),
                                 ({**self.manifest, 'files': []}, 'nonempty list'),
                                 ({**self.manifest, 'files': [self.record] * 2}, 'duplicate path')]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                verify(self.root, manifest)

    def test_rehashed_invalid_pair_fails_validation(self):
        report = json.loads(self.raw)
        report['pairs'][0]['direct']['samples'] = 47
        raw = json.dumps(report).encode()
        self.path.write_bytes(raw)
        self.record['sha256'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, r'session.json: pairs\[0\].direct.*samples'):
            verify(self.root, self.manifest)

    def test_cli_round_trip_and_malformed_manifest(self):
        path = self.root / 'manifest.json'
        def run(*args):
            return subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'day46_manifest.py'), *args],
                                  cwd=self.root, text=True, capture_output=True)
        self.assertEqual(run('create', path, self.path.name).returncode, 0)
        self.assertEqual(run('verify', path).returncode, 0)
        self.assertEqual(run('create', self.path, self.path.name).returncode, 2)
        self.assertEqual(self.path.read_bytes(), self.raw)
        for raw, reason in [('{', 'line 1'), ('{"x":1,"x":2}', 'duplicate JSON key')]:
            path.write_text(raw)
            result = run('verify', path)
            self.assertEqual(result.returncode, 2)
            self.assertIn(reason, result.stderr)
