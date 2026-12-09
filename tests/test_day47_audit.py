import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from day47_audit import COMPARISON, INPUTS, MANIFEST, audit

ROOT = Path(__file__).resolve().parents[1]


class EvidenceChainTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        # Reuse local Git objects without checking out unrelated evidence.
        subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout',
                        str(ROOT), str(self.root)], check=True)
        for name in (*INPUTS, MANIFEST, COMPARISON, 'DAY44.md', 'DAY46.md'):
            shutil.copyfile(ROOT / name, self.root / name)

    def change_record(self, **changes):
        path = self.root / MANIFEST
        manifest = json.loads(path.read_text())
        manifest['files'][0].update(changes)
        path.write_text(json.dumps(manifest))

    def test_published_chain(self):
        audit(self.root)

    def test_changed_input_bytes(self):
        with (self.root / INPUTS[0]).open('ab') as output:
            output.write(b'\n')
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            audit(self.root)

    def test_missing_artifacts(self):
        for name in (*INPUTS, COMPARISON, MANIFEST, 'DAY44.md', 'DAY46.md'):
            with self.subTest(name=name):
                (self.root / name).unlink()
                with self.assertRaisesRegex(ValueError, name + ': missing file'):
                    audit(self.root)
                shutil.copyfile(ROOT / name, self.root / name)

    def test_manifest_schema_disagrees(self):
        fields = json.loads((self.root / MANIFEST).read_text())['files'][0]['metadata']
        self.change_record(metadata={**fields, 'schema_version': 1})
        with self.assertRaisesRegex(ValueError, 'metadata.schema_version'):
            audit(self.root)

    def test_unverifiable_and_removed_git_reference(self):
        for ref, message in [('1' * 40, 'data_git_revision'), (None, 'manifest differs')]:
            with self.subTest(ref=ref):
                self.change_record(data_git_revision=ref)
                with self.assertRaisesRegex(ValueError, message):
                    audit(self.root)

    def test_traversal_and_report_symlink(self):
        self.change_record(path='../data.json')
        with self.assertRaisesRegex(ValueError, 'unsafe path'):
            audit(self.root)
        shutil.copyfile(ROOT / MANIFEST, self.root / MANIFEST)
        path = self.root / 'DAY44.md'
        path.unlink()
        path.symlink_to(ROOT / path.name)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            audit(self.root)

    def test_stale_comparison_and_unsupported_provenance(self):
        path = self.root / COMPARISON
        for change in ('difference', 'experiment_revision'):
            with self.subTest(change=change):
                result = json.loads((ROOT / COMPARISON).read_text())
                if change == 'difference':
                    result['between_sessions'][0]['difference'] = 0
                else:
                    result['experiment_revision'] = '1' * 40
                path.write_text(json.dumps(result))
                with self.assertRaisesRegex(ValueError, 'stale or unsupported'):
                    audit(self.root)

    def test_changed_published_cells(self):
        for name, old, new, reason in [
                ('DAY44.md', '−1.691', '−1.690', 'between-session'),
                ('DAY44.md', '+0.085', '+0.084', 'within-session'),
                ('DAY46.md', 'c1d3cf30', 'd1d3cf30', 'digest table')]:
            with self.subTest(reason=reason):
                path = self.root / name
                path.write_text(path.read_text().replace(old, new))
                with self.assertRaisesRegex(ValueError, reason):
                    audit(self.root)
                shutil.copyfile(ROOT / name, path)

    def test_added_prose_requires_review(self):
        with (self.root / 'DAY44.md').open('a') as output:
            output.write('\nThe file digest authenticates the operator.\n')
        with self.assertRaisesRegex(ValueError, 'report differs'):
            audit(self.root)
