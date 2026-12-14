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

    def test_review_fingerprints_the_files_before_running_them(self) -> None:
        """Regression: the review once hashed after running the tests, so the
        bytecode Python left behind changed the fingerprint and a fresh copy
        of the same script could never match its own sign-off."""
        import shutil
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pristine = tmp_path / "pristine" / "phish-check"
            shutil.copytree(PACKAGE / "scripts" / "phish-check", pristine,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            reviewed = tmp_path / "work" / "phish-check"
            shutil.copytree(pristine, reviewed)
            with mock.patch.object(lock, "WORK", tmp_path / "work"):
                self.assertEqual(lock.review(reviewed, tmp_path / "out"), 0)
            statement = json.loads((tmp_path / "out" / "phish-check.sign-off.json").read_text())
            pristine_digest = lock.signoff.tree_digest(lock.file_hashes(pristine))
            self.assertEqual(statement["tree_sha256"], pristine_digest)
            self.assertFalse(list(reviewed.rglob("__pycache__")), "the review left bytecode behind")

    def test_review_sheet_says_a_person_decides(self) -> None:
        sheet = lock.review_sheet(GOOD_MANIFEST, [lock.Check("x", True, "ok")], [("demo.py", "ab" * 32)])
        self.assertIn("A person still decides", sheet)
        self.assertIn("ab" * 32, sheet)



ROUTE_V4_HEADER = "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"
LO_UNREACHABLE_V6 = "00000000000000000000000000000000 00 00000000000000000000000000000000 00 00000000000000000000000000000000 ffffffff 00000001 00000000 00200200       lo\n"


class AgentBoxTests(unittest.TestCase):
    def test_default_route_is_found(self) -> None:
        default = ROUTE_V4_HEADER + "eth0\t00000000\t010011AC\t0003\t0\t0\t0\t00000000\t0\t0\t0\n"
        self.assertTrue(lock.has_default_route(default, ""))

    def test_private_network_only_has_no_route_out(self) -> None:
        private = ROUTE_V4_HEADER + "eth0\t000012AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0\n"
        self.assertFalse(lock.has_default_route(private, LO_UNREACHABLE_V6))
        self.assertFalse(lock.has_default_route("", ""))

    def test_ipv6_default_route_is_found(self) -> None:
        v6 = LO_UNREACHABLE_V6.replace("lo", "eth0")
        self.assertTrue(lock.has_default_route(ROUTE_V4_HEADER, v6))

    def test_credentials_in_the_box_are_found(self) -> None:
        self.assertEqual(lock.credentials_in({"ANTHROPIC_API_KEY": lock.PLACEHOLDER_KEY}), [])
        self.assertEqual(lock.credentials_in({}), [])
        self.assertEqual(
            lock.credentials_in({"ANTHROPIC_API_KEY": "real", "CLAUDE_CODE_OAUTH_TOKEN": "t"}),
            ["ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"],
        )

    def test_agent_command_keeps_the_agent_narrow(self) -> None:
        command = lock.agent_command(12)
        self.assertIn("--bare", command)
        self.assertEqual(command[command.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(command[command.index("--max-turns") + 1], "12")
        self.assertIn("Bash(python3 *)", command)
        self.assertNotIn("Bash", command[command.index("--allowedTools") + 1:command.index("--disallowedTools")])
        self.assertNotIn("--dangerously-skip-permissions", command)
        self.assertNotIn("bypassPermissions", command)

    def test_parse_max_turns(self) -> None:
        self.assertEqual(lock.parse_max_turns([]), lock.DEFAULT_MAX_TURNS)
        self.assertEqual(lock.parse_max_turns(["--max-turns", "5"]), 5)
        for bad in (["--max-turns"], ["--max-turns", "0"], ["--max-turns", "999"], ["--turns", "5"], ["--max-turns", "-1"]):
            with self.subTest(args=bad), self.assertRaises(ValueError):
                lock.parse_max_turns(bad)

    def test_snapshot_copies_plain_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_script(root / "candidates")
            copy = lock.snapshot_candidate("demo", candidates=root / "candidates", work=root / "work")
            self.assertEqual(copy, root / "work" / "candidates" / "demo")
            self.assertEqual((copy / "demo.py").read_text(), "print('hi')\n")

    def test_snapshot_refuses_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script_dir = make_script(root / "candidates")
            (script_dir / "fixtures" / "passwd").symlink_to("/etc/passwd")
            with self.assertRaisesRegex(ValueError, "links"):
                lock.snapshot_candidate("demo", candidates=root / "candidates", work=root / "work")

    def test_snapshot_refuses_bad_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            lock.snapshot_candidate("../etc", candidates=Path(tmp), work=Path(tmp))

if __name__ == "__main__":
    unittest.main()


class KeptScriptTests(unittest.TestCase):
    """run_kept: the copy that runs is the copy checked, and nothing runs
    without a sign-off. Signature checking itself is in test_signoff.py."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.saved = {k: getattr(lock, k) for k in ("LIBRARY", "KEPT", "WORK", "read_sign_offs", "run_script")}
        lock.LIBRARY, lock.KEPT, lock.WORK = root / "library", root / "kept", root / "work"
        for folder in (lock.LIBRARY, lock.KEPT, lock.WORK):
            folder.mkdir()
        self.script = make_script(lock.KEPT)
        self.ran = []
        lock.run_script = lambda script_dir, *_: self.ran.append(script_dir) or subprocess_ok()

    def tearDown(self):
        for key, value in self.saved.items():
            setattr(lock, key, value)
        self._tmp.cleanup()

    def sign_offs(self, decision: str, script_dir: Path):
        digest = lock.signoff.tree_digest(lock.file_hashes(script_dir))
        return [lock.signoff.SignOff("1.json", "reviewer", decision, "demo", "0.0.1", digest)]

    def test_unsigned_kept_script_does_not_run(self):
        lock.read_sign_offs = lambda: ([], [])
        self.assertEqual(lock.run_kept("demo"), 1)
        self.assertEqual(self.ran, [])

    def test_signed_kept_script_runs_from_the_scratch_copy(self):
        lock.read_sign_offs = lambda: (self.sign_offs("keep", self.script), [])
        self.assertEqual(lock.run_kept("demo"), 0)
        self.assertEqual(self.ran, [lock.WORK / "kept" / "demo"])

    def test_revoked_kept_script_does_not_run(self):
        lock.read_sign_offs = lambda: (self.sign_offs("keep", self.script) + self.sign_offs("revoke", self.script), [])
        self.assertEqual(lock.run_kept("demo"), 1)

    def test_kept_script_cannot_take_a_library_name(self):
        make_script(lock.LIBRARY)
        lock.read_sign_offs = lambda: (self.sign_offs("keep", self.script), [])
        with self.assertRaisesRegex(ValueError, "library script"):
            lock.run_kept("demo")


def subprocess_ok():
    import subprocess
    return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
