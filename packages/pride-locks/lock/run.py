"""pride-locks controller: checks the box is locked, runs a script, reviews one.

Commands (run inside the container):
    check-box          Check the box is locked down. Exit 1 if not.
    list               List the scripts in this lock's library.
    run SCRIPT         Check the box, then run SCRIPT on /inbox into /outbox/SCRIPT.
    review SCRIPT      Check the box, then review SCRIPT: tests, code checks,
                       secret scan, same-output-twice check. Writes a review
                       sheet to /outbox/review/SCRIPT.md. Exit 1 if any check fails.

Fails closed: `run` and `review` refuse to start if any box check fails.
Standard library only. Side effects: writes under /outbox and /work only;
starts the script and its tests as child processes with a minimal environment.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

LIBRARY = Path("/opt/pride-locks/scripts")
INBOX = Path("/inbox")
OUTBOX = Path("/outbox")
WORK = Path("/work")

ST_RDONLY = 1  # os.ST_RDONLY; spelled out so the meaning is visible here.
CHILD_TIMEOUT_SECONDS = 300
REQUIRED_MANIFEST_KEYS = (
    "name", "version", "language", "entry", "tests", "fixtures", "network",
    "purpose", "inputs", "outputs", "touches", "limits",
)
SCRIPT_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")

# Imports a script that declares "network": false must not use.
NETWORK_MODULES = {
    "socket", "ssl", "http.client", "urllib.request", "ftplib", "smtplib",
    "poplib", "imaplib", "telnetlib", "xmlrpc.client", "asyncio",
    "requests", "httpx", "aiohttp", "urllib3",
}

# Shapes of real credentials. A match fails review; the script must not ship it.
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\b(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    "Slack token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    "Anthropic API key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"),
    "OpenAI-style API key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
}


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


# ── Box checks (read /proc and the mounts; change nothing) ──────────────────
def _proc_status() -> dict[str, str]:
    fields = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def _network_interfaces() -> list[str]:
    lines = Path("/proc/net/dev").read_text().splitlines()[2:]
    return sorted(line.split(":", 1)[0].strip() for line in lines if ":" in line)


def _is_read_only(path: Path) -> bool:
    return bool(os.statvfs(path).f_flag & ST_RDONLY)


def box_checks() -> list[Check]:
    status = _proc_status()
    interfaces = _network_interfaces()
    checks = [
        Check("not root", os.getuid() != 0 and os.geteuid() != 0, f"running as user {os.geteuid()}"),
        Check("no extra powers", int(status.get("CapEff", "1"), 16) == 0, f"effective capabilities {status.get('CapEff', 'unknown')}"),
        Check("can't gain powers", status.get("NoNewPrivs") == "1", f"no-new-privileges is {status.get('NoNewPrivs', 'unknown')}"),
        Check("system call filter on", status.get("Seccomp") == "2", f"seccomp mode {status.get('Seccomp', 'unknown')}"),
        Check("no network", interfaces == ["lo"], f"network interfaces: {', '.join(interfaces) or 'none'}"),
        Check("system files read-only", _is_read_only(Path("/")), "root filesystem"),
    ]
    for path, want_read_only in ((INBOX, True), (OUTBOX, False), (WORK, False)):
        if not path.is_dir():
            checks.append(Check(f"{path} mounted", False, f"{path} is missing"))
            continue
        read_only = _is_read_only(path)
        if want_read_only:
            checks.append(Check(f"{path} read-only", read_only, f"{path} is {'read-only' if read_only else 'writable'}"))
        else:
            writable = os.access(path, os.W_OK)
            checks.append(Check(f"{path} writable", writable and not read_only, f"{path} is {'writable' if writable else 'not writable'}"))
    return checks


def print_checks(title: str, checks: list[Check]) -> None:
    print(title)
    for check in checks:
        print(f"  [{'PASS' if check.passed else 'FAIL'}] {check.name}: {check.detail}")


def require_locked_box() -> bool:
    checks = box_checks()
    if all(c.passed for c in checks):
        return True
    print_checks("The box is not locked down, so nothing will run:", [c for c in checks if not c.passed])
    print("Start it with the compose file in this package; see README.md.")
    return False


# ── Script library ──────────────────────────────────────────────────────────
def load_manifest(script_dir: Path) -> dict:
    """Read and validate manifest.json. Raises ValueError with a plain reason."""
    path = script_dir / "manifest.json"
    if not path.is_file():
        raise ValueError(f"{script_dir.name}: manifest.json is missing")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED_MANIFEST_KEYS if key not in manifest]
    if missing:
        raise ValueError(f"{script_dir.name}: manifest is missing {', '.join(missing)}")
    if manifest["name"] != script_dir.name:
        raise ValueError(f"{script_dir.name}: manifest name '{manifest['name']}' doesn't match its folder")
    if manifest["language"] != "python":
        raise ValueError(f"{script_dir.name}: only python scripts are supported in this version")
    if manifest["network"] is not False:
        raise ValueError(f"{script_dir.name}: scripts in this version must declare \"network\": false")
    for key in ("entry", "tests"):
        file = script_dir / manifest[key]
        if file.parent != script_dir or not file.is_file():
            raise ValueError(f"{script_dir.name}: {key} file '{manifest[key]}' not found in the script folder")
    if not (script_dir / manifest["fixtures"]).is_dir():
        raise ValueError(f"{script_dir.name}: fixtures folder '{manifest['fixtures']}' not found")
    return manifest


def find_script(name: str, library: Path = LIBRARY) -> Path:
    if not SCRIPT_NAME.match(name):
        raise ValueError(f"'{name}' is not a valid script name")
    script_dir = library / name
    if not script_dir.is_dir():
        raise ValueError(f"no script called '{name}' in this lock (try: list)")
    return script_dir


def child_env() -> dict[str, str]:
    """Minimal environment for child processes. Nothing inherited."""
    tmp = WORK / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    return {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "TMPDIR": str(tmp),
        "HOME": str(tmp),
    }


def run_script(script_dir: Path, manifest: dict, inbox: Path, outbox: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(script_dir / manifest["entry"]), "--inbox", str(inbox), "--outbox", str(outbox)],
        env=child_env(), capture_output=True, text=True, timeout=CHILD_TIMEOUT_SECONDS, check=False,
    )


# ── Review checks (pure where possible) ─────────────────────────────────────
def python_files(script_dir: Path) -> list[Path]:
    return sorted(p for p in script_dir.rglob("*.py") if p.is_file())


def syntax_check(files: list[Path]) -> Check:
    for file in files:
        try:
            compile(file.read_text(encoding="utf-8"), str(file), "exec")
        except SyntaxError as error:
            return Check("code parses", False, f"{file.name} line {error.lineno}: {error.msg}")
    return Check("code parses", True, f"{len(files)} Python file(s)")


def imported_modules(source: str) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
            modules.update(f"{node.module}.{alias.name}" for alias in node.names)
    return modules


def network_import_check(files: list[Path]) -> Check:
    hits = []
    for file in files:
        for module in sorted(imported_modules(file.read_text(encoding="utf-8"))):
            if module in NETWORK_MODULES or module.split(".")[0] in NETWORK_MODULES:
                hits.append(f"{file.name} imports {module}")
    if hits:
        return Check("no network code", False, "; ".join(hits))
    return Check("no network code", True, "no networking modules imported")


def secret_scan(script_dir: Path) -> Check:
    hits = []
    for file in sorted(p for p in script_dir.rglob("*") if p.is_file()):
        text = file.read_text(encoding="utf-8", errors="replace")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                hits.append(f"{label} in {file.relative_to(script_dir)}")
    if hits:
        return Check("no secrets", False, "; ".join(hits))
    return Check("no secrets", True, f"{len(SECRET_PATTERNS)} credential patterns, none found")


def file_hashes(script_dir: Path) -> list[tuple[str, str]]:
    return [
        (str(p.relative_to(script_dir)), hashlib.sha256(p.read_bytes()).hexdigest())
        for p in sorted(script_dir.rglob("*")) if p.is_file()
    ]


def same_output_twice(first: Path, second: Path) -> Check:
    def snapshot(root: Path) -> dict[str, bytes]:
        return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}

    a, b = snapshot(first), snapshot(second)
    if not a:
        return Check("same output twice", False, "the script wrote nothing")
    if a != b:
        differing = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        return Check("same output twice", False, f"outputs differ: {', '.join(differing)}")
    return Check("same output twice", True, f"{len(a)} output file(s) identical across two runs")


def review_sheet(manifest: dict, checks: list[Check], hashes: list[tuple[str, str]]) -> str:
    verdict = "PASSED the automatic checks" if all(c.passed for c in checks) else "FAILED the automatic checks"
    lines = [
        f"# Review sheet: {manifest['name']} {manifest['version']}",
        "",
        f"Result: {verdict}. A person still decides whether to keep it.",
        "",
        "## What it says it does",
        "",
        f"- Purpose: {manifest['purpose']}",
        f"- Reads: {manifest['inputs']}",
        f"- Writes: {manifest['outputs']}",
        f"- Touches: {manifest['touches']}",
        f"- Limits: {manifest['limits']}",
        "",
        "## Automatic checks",
        "",
    ]
    lines += [f"- {'PASS' if c.passed else 'FAIL'}: {c.name} ({c.detail})" for c in checks]
    lines += [
        "",
        "## Before you keep it, a person checks",
        "",
        "- [ ] I read the script from top to bottom, or someone I trust did.",
        "- [ ] It only reads and writes what \"Touches\" says.",
        "- [ ] I ran it on one real sample and the result made sense.",
        "- [ ] I saved the file fingerprints below with the copy I keep.",
        "",
        "## File fingerprints (SHA-256)",
        "",
    ]
    lines += [f"- `{digest}`  {name}" for name, digest in hashes]
    return "\n".join(lines) + "\n"


def review(script_dir: Path) -> int:
    manifest = load_manifest(script_dir)
    files = python_files(script_dir)
    checks = [syntax_check(files), network_import_check(files), secret_scan(script_dir)]

    tests = subprocess.run(
        [sys.executable, "-I", "-m", "unittest", "discover", "-s", str(script_dir), "-t", str(script_dir), "-p", manifest["tests"]],
        env=child_env(), cwd=WORK, capture_output=True, text=True, timeout=CHILD_TIMEOUT_SECONDS, check=False,
    )
    summary = (tests.stderr.strip().splitlines() or ["no output"])[-1]
    checks.append(Check("tests pass", tests.returncode == 0, summary))

    fixtures = script_dir / manifest["fixtures"]
    first, second = WORK / "review" / "first", WORK / "review" / "second"
    runs = [run_script(script_dir, manifest, fixtures, out) for out in (first, second)]
    if all(r.returncode == 0 for r in runs):
        checks.append(same_output_twice(first, second))
    else:
        checks.append(Check("same output twice", False, f"the script exited with {runs[0].returncode}/{runs[1].returncode}"))

    sheet_dir = OUTBOX / "review"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    sheet = sheet_dir / f"{manifest['name']}.md"
    sheet.write_text(review_sheet(manifest, checks, file_hashes(script_dir)), encoding="utf-8")
    print_checks(f"Review of {manifest['name']} {manifest['version']}:", checks)
    print(f"Review sheet: {sheet}")
    return 0 if all(c.passed for c in checks) else 1


# ── Command line ────────────────────────────────────────────────────────────
USAGE = "usage: pride-lock {check-box | list | run SCRIPT | review SCRIPT}"


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0 if argv else 2
    command, args = argv[0], argv[1:]

    if command == "check-box":
        checks = box_checks()
        print_checks("Box checks:", checks)
        return 0 if all(c.passed for c in checks) else 1
    if command == "list":
        for script_dir in sorted(p for p in LIBRARY.iterdir() if p.is_dir()):
            manifest = load_manifest(script_dir)
            print(f"{manifest['name']} {manifest['version']}: {manifest['purpose']}")
        return 0
    if command not in ("run", "review") or len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    if not require_locked_box():
        return 1
    try:
        script_dir = find_script(args[0])
        if command == "review":
            return review(script_dir)
        manifest = load_manifest(script_dir)
    except ValueError as error:
        print(f"pride-lock: {error}", file=sys.stderr)
        return 2
    result = run_script(script_dir, manifest, INBOX, OUTBOX / manifest["name"])
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
