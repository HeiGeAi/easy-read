"""The glossary must never replace its source or template."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.test_glossary import BASE, SCRIPT


class OutputGuardTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "terms.json"
        self.original = json.dumps(BASE).encode()
        self.source.write_bytes(self.original)

    def assert_refused(self, dest, script=SCRIPT):
        result = subprocess.run([sys.executable, script, self.source, dest], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_same_input_and_output(self):
        self.assert_refused(self.source)

    def test_redirected_stdin_cannot_replace_its_source(self):
        with self.source.open('rb') as stream:
            result = subprocess.run([sys.executable, SCRIPT, '-', self.source],
                                    stdin=stream, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_symlink_alias(self):
        link = self.root / "alias.html"
        link.symlink_to(self.source)
        self.assert_refused(link)
        self.assertTrue(link.is_symlink())

    def test_hardlink_alias(self):
        link = self.root / "alias.html"
        os.link(self.source, link)
        self.assert_refused(link)
        self.assertTrue(link.samefile(self.source))

    def test_template_is_protected(self):
        script = self.root / "scripts/generate_glossary.py"
        template = self.root / "assets/glossary_template.html"
        script.parent.mkdir()
        template.parent.mkdir()
        shutil.copyfile(SCRIPT, script)
        shutil.copyfile(Path(SCRIPT).parents[1] / "assets/glossary_template.html", template)
        original = template.read_bytes()
        self.assert_refused(template, script)
        self.assertEqual(template.read_bytes(), original)

    def test_replacing_existing_output_preserves_other_hardlinks(self):
        dest = self.root / "output.html"
        dest.write_bytes(b"draft")
        other = self.root / "keep.html"
        os.link(dest, other)
        subprocess.run([sys.executable, SCRIPT, self.source, dest], capture_output=True, check=True)
        self.assertIn(b"CRISPR", dest.read_bytes())
        self.assertEqual(other.read_bytes(), b"draft")
