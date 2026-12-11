"""Exercise the publication guard in disposable Git indexes with empty files."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import day21_publication_check as publication


class EnvironmentFileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.rules = (publication.ROOT / ".gitignore").read_text(encoding="utf-8")
        self.ignore = self.root / ".gitignore"
        root = patch.object(publication, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        publication.git("init", "-q")
        publication.git("config", "core.excludesFile", os.devnull)

    def test_public_template_and_ignored_local_files(self):
        self.ignore.write_text(self.rules, encoding="utf-8")
        for name in (".env.example", ".env", ".env.local"):
            (self.root / name).touch()
        publication.git("add", ".env.example")
        publication.check_environment_files()

    def test_ignore_rules_do_not_hide_tracked_files(self):
        for name in (".env", "nested/.env.local"):
            with self.subTest(name=name):
                self.ignore.write_text("", encoding="utf-8")
                path = self.root / name
                path.parent.mkdir(exist_ok=True)
                path.touch()
                publication.git("add", name)
                self.ignore.write_text(self.rules, encoding="utf-8")
                with self.assertRaisesRegex(SystemExit, "tracked environment"):
                    publication.check_environment_files()
                publication.git("update-index", "--force-remove", name)

    def test_missing_ignore_rule_is_rejected(self):
        self.ignore.write_text(".env\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "ignore rule"):
            publication.check_environment_files()
