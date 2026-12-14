"""Host-side tests for signed sign-offs (lock/signoff.py).

Run from packages/pride-locks:
    python3 -I -m unittest discover -s tests -t tests

The verdict tests use a stand-in verifier. The OpenSSH tests make a throwaway
key and run the real ssh-keygen; they are skipped where ssh-keygen is missing
(CI runs them).
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("lock_signoff", PACKAGE / "lock" / "signoff.py")
signoff = importlib.util.module_from_spec(_spec)
sys.modules["lock_signoff"] = signoff  # dataclasses look the module up by name
_spec.loader.exec_module(signoff)

MANIFEST = {"name": "demo", "version": "0.1.0"}
HASHES = [("demo.py", "a" * 64), ("test_demo.py", "b" * 64)]
SSH_KEYGEN = shutil.which("ssh-keygen")


def write_statement(folder: Path, file: str, decision: str = "keep", hashes=HASHES) -> Path:
    path = folder / file
    statement = signoff.make_statement(MANIFEST, hashes, "2026-12-09", decision)
    path.write_text(signoff.statement_text(statement), encoding="utf-8")
    return path


def trust_all(_statement: Path, signature: Path) -> str | None:
    """Stand-in verifier: a signature file reading 'ok' counts, signed by 'reviewer'."""
    return "reviewer" if signature.read_text() == "ok" else None


class StatementTests(unittest.TestCase):
    def test_tree_digest_ignores_order_but_not_names(self):
        self.assertEqual(signoff.tree_digest(HASHES), signoff.tree_digest(list(reversed(HASHES))))
        renamed = [("other.py", "a" * 64), HASHES[1]]
        self.assertNotEqual(signoff.tree_digest(HASHES), signoff.tree_digest(renamed))

    def test_statement_round_trips(self):
        text = signoff.statement_text(signoff.make_statement(MANIFEST, HASHES, "2026-12-09"))
        self.assertIn('"decision": "keep"', text)
        self.assertEqual(signoff.parse_statement(text)["script"], "demo")

    def test_unknown_decision_is_refused(self):
        with self.assertRaises(ValueError):
            signoff.make_statement(MANIFEST, HASHES, "2026-12-09", "approve-everything")
        text = signoff.statement_text(signoff.make_statement(MANIFEST, HASHES, "2026-12-09"))
        with self.assertRaises(ValueError):
            signoff.parse_statement(text.replace('"keep"', '"maybe"'))

    def test_edited_file_list_breaks_the_tree_digest(self):
        statement = signoff.make_statement(MANIFEST, HASHES, "2026-12-09")
        statement["files"]["demo.py"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "tree_sha256"):
            signoff.parse_statement(json.dumps(statement))

    def test_extra_or_missing_fields_are_refused(self):
        statement = signoff.make_statement(MANIFEST, HASHES, "2026-12-09")
        with self.assertRaises(ValueError):
            signoff.parse_statement(json.dumps({**statement, "run_as": "root"}))
        del statement["reviewed"]
        with self.assertRaises(ValueError):
            signoff.parse_statement(json.dumps(statement))


class VerdictTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        self.digest = signoff.tree_digest(HASHES)

    def tearDown(self):
        self._tmp.cleanup()

    def sign(self, path: Path, good: bool = True) -> None:
        path.with_name(path.name + ".sig").write_text("ok" if good else "forged")

    def decide(self, digest: str | None = None):
        sign_offs, skipped = signoff.read_sign_offs(self.folder, trust_all)
        return signoff.verdict(sign_offs, "demo", digest or self.digest), skipped

    def test_no_sign_offs_means_it_does_not_run(self):
        decision, _ = self.decide()
        self.assertFalse(decision.may_run)
        self.assertEqual(decision.state, "not signed")

    def test_a_signed_keep_lets_it_run(self):
        self.sign(write_statement(self.folder, "1-demo-keep.json"))
        decision, skipped = self.decide()
        self.assertTrue(decision.may_run, decision)
        self.assertEqual(skipped, [])

    def test_an_unsigned_or_forged_keep_does_not_count(self):
        write_statement(self.folder, "1-demo-keep.json")
        self.sign(write_statement(self.folder, "2-demo-keep.json"), good=False)
        decision, skipped = self.decide()
        self.assertFalse(decision.may_run)
        self.assertEqual(len(skipped), 2)

    def test_changed_files_do_not_run(self):
        self.sign(write_statement(self.folder, "1-demo-keep.json"))
        decision, _ = self.decide(digest="f" * 64)
        self.assertFalse(decision.may_run)
        self.assertEqual(decision.state, "changed")

    def test_a_revoke_wins_whatever_its_order(self):
        self.sign(write_statement(self.folder, "2-demo-keep.json"))
        self.sign(write_statement(self.folder, "1-demo-revoke.json", decision="revoke"))
        decision, _ = self.decide()
        self.assertFalse(decision.may_run)
        self.assertEqual(decision.state, "revoked")

    def test_a_keep_for_another_script_does_not_count(self):
        other = signoff.make_statement({"name": "other", "version": "1"}, HASHES, "2026-12-09")
        path = self.folder / "1-other-keep.json"
        path.write_text(signoff.statement_text(other))
        self.sign(path)
        self.assertFalse(self.decide()[0].may_run)

    def test_linked_statements_are_skipped(self):
        real = write_statement(self.folder, "real.json")
        self.sign(real)
        link = self.folder / "linked.json"
        link.symlink_to(real)
        self.sign(link)
        _, skipped = self.decide()
        self.assertTrue(any("links" in note for note in skipped))


@unittest.skipUnless(SSH_KEYGEN, "ssh-keygen not installed here; CI runs these")
class OpenSSHTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.env = {"PATH": "/usr/bin:/bin", "HOME": str(self.root), "LANG": "C.UTF-8"}
        self.key = self.root / "key"
        self.keygen("-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(self.key))
        public = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        self.allowed = self.root / "allowed_signers"
        self.allowed.write_text(f'reviewer@example.org namespaces="{signoff.NAMESPACE}" {public}\n')
        self.statement = write_statement(self.root, "demo-keep.json")
        self.verify = signoff.ssh_verifier(self.allowed, self.env)

    def tearDown(self):
        self._tmp.cleanup()

    def keygen(self, *args: str) -> None:
        subprocess.run([SSH_KEYGEN, *args], env=self.env, check=True, capture_output=True)

    def sign(self, namespace: str = signoff.NAMESPACE) -> Path:
        self.keygen("-Y", "sign", "-f", str(self.key), "-n", namespace, str(self.statement))
        return self.statement.with_name(self.statement.name + ".sig")

    def test_a_listed_key_verifies(self):
        self.assertEqual(self.verify(self.statement, self.sign()), "reviewer@example.org")

    def test_a_changed_statement_fails(self):
        signature = self.sign()
        self.statement.write_text(self.statement.read_text().replace('"keep"', '"revoke"'))
        self.assertIsNone(self.verify(self.statement, signature))

    def test_another_namespace_fails(self):
        self.assertIsNone(self.verify(self.statement, self.sign(namespace="git")))

    def test_an_unlisted_key_fails(self):
        signature = self.sign()
        self.allowed.write_text("")
        self.assertIsNone(self.verify(self.statement, signature))


if __name__ == "__main__":
    unittest.main()
