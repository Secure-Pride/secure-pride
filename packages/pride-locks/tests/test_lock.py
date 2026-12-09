"""Host-side tests for the pride-locks controller's review checks.

Run from packages/pride-locks:
    python3 -I -m unittest discover -s tests -t tests

These cover the pure checks. The box checks need the real container and are
exercised by tests/box-invariants.sh (CI runs both).
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("lock_run", PACKAGE / "lock" / "run.py")
lock = importlib.util.module_from_spec(_spec)
sys.modules["lock_run"] = lock  # dataclasses look the module up by name
_spec.loader.exec_module(lock)

GOOD_MANIFEST = {
    "name": "demo", "version": "0.0.1", "language": "python", "entry": "demo.py",
    "tests": "test_demo.py", "fixtures": "fixtures", "network": False,
    "purpose": "p", "inputs": "i", "outputs": "o", "touches": "t", "limits": "l",
}


def make_script(root: Path, manifest: dict | None = None, source: str = "print('hi')\n") -> Path:
    script_dir = root / "demo"
    (script_dir / "fixtures").mkdir(parents=True)
    (script_dir / "demo.py").write_text(source)
    (script_dir / "test_demo.py").write_text("")
    (script_dir / "manifest.json").write_text(json.dumps(manifest or GOOD_MANIFEST))
    return script_dir


class ManifestTests(unittest.TestCase):
    def test_good_manifest_loads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(lock.load_manifest(make_script(Path(tmp)))["name"], "demo")

    def test_network_true_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "network"):
                lock.load_manifest(make_script(Path(tmp), {**GOOD_MANIFEST, "network": True}))

    def test_missing_keys_are_named(self) -> None:
        manifest = {k: v for k, v in GOOD_MANIFEST.items() if k != "touches"}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "touches"):
                lock.load_manifest(make_script(Path(tmp), manifest))

    def test_entry_outside_script_folder_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "entry"):
                lock.load_manifest(make_script(Path(tmp), {**GOOD_MANIFEST, "entry": "../demo/demo.py"}))

    def test_script_names_cannot_escape_the_library(self) -> None:
        for bad in ("../etc", "Demo", "", "a/b"):
            with self.assertRaises(ValueError):
                lock.find_script(bad, library=Path("/nonexistent"))


class ReviewCheckTests(unittest.TestCase):
    def test_network_imports_fail_review(self) -> None:
        for source in ("import socket\n", "from urllib.request import urlopen\n", "import requests\n", "from http import client\n"):
            with tempfile.TemporaryDirectory() as tmp:
                script_dir = make_script(Path(tmp), source=source)
                self.assertFalse(lock.network_import_check(lock.python_files(script_dir)).passed, source)

    def test_parsing_imports_pass_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script_dir = make_script(Path(tmp), source="from urllib.parse import urlsplit\nimport json\n")
            self.assertTrue(lock.network_import_check(lock.python_files(script_dir)).passed)

    def test_secret_scan_finds_a_planted_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script_dir = make_script(Path(tmp), source="KEY = 'AKIA" + "ABCDEFGHIJKLMNOP'\n")
            result = lock.secret_scan(script_dir)
            self.assertFalse(result.passed)
            self.assertIn("AWS access key", result.detail)

    def test_syntax_error_fails_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script_dir = make_script(Path(tmp), source="def broken(:\n")
            self.assertFalse(lock.syntax_check(lock.python_files(script_dir)).passed)

    def test_different_outputs_fail_the_determinism_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "a", Path(tmp) / "b"
            first.mkdir(), second.mkdir()
            (first / "out.txt").write_text("1")
            (second / "out.txt").write_text("2")
            self.assertFalse(lock.same_output_twice(first, second).passed)
            (second / "out.txt").write_text("1")
            self.assertTrue(lock.same_output_twice(first, second).passed)

    def test_empty_output_fails_the_determinism_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(lock.same_output_twice(Path(tmp), Path(tmp)).passed)

    def test_review_sheet_says_a_person_decides(self) -> None:
        sheet = lock.review_sheet(GOOD_MANIFEST, [lock.Check("x", True, "ok")], [("demo.py", "ab" * 32)])
        self.assertIn("A person still decides", sheet)
        self.assertIn("ab" * 32, sheet)


if __name__ == "__main__":
    unittest.main()
