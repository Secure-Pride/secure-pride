"""pride-locks controller: checks the box is locked, runs a script, reviews one,
or runs the agent.

Commands (run inside the container):
    check-box          Check the box is locked down. Exit 1 if not.
    check-agent-box    Check the agent's box: locked, no route out, no model key
                       inside, gatekeeper answering, /task read-only. Exit 1 if not.
    list               List the library scripts, and each kept script with
                       whether its signed sign-off lets it run.
    run SCRIPT         Check the box, then run SCRIPT on /inbox into /outbox/SCRIPT.
                       A kept script (from /kept) runs only if a signed sign-off
                       in /sign-offs covers its exact files and none revokes it.
    review SCRIPT      Check the box, then review SCRIPT: tests, code checks,
                       secret scan, same-output-twice check. Writes a review
                       sheet to /outbox/review/SCRIPT.md. Exit 1 if any check fails.
    agent [--max-turns N]
                       Check the agent's box, then have Claude Code do the job in
                       /task/TASK.md, writing one script to /outbox/scripts/.
                       The agent's box mounts task/ and drafts/ only: it never
                       sees your inbox or the lock's outbox.
    review-new NAME    Check the box, copy /candidates/NAME into scratch space,
                       and review that copy. The sheet goes to /outbox/NAME.md.

When every review check passes, review and review-new also write
NAME.sign-off.json beside the sheet: the statement a person signs to keep the
script (see tools/sign-off.sh).

Fails closed: every command but check-box, check-agent-box and list refuses to
start if any box check fails. Standard library only. Side effects: writes under
/outbox and /work only; starts scripts, their tests and the agent as child
processes with a minimal environment.
"""

from __future__ import annotations

import ast
import hashlib
import http.client
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# python -I leaves the script's own folder off sys.path; the folder is
# root-owned and read-only in the box, so adding it back is safe.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import signoff  # noqa: E402

LIBRARY = Path("/opt/pride-locks/scripts")
INBOX = Path("/inbox")
OUTBOX = Path("/outbox")
WORK = Path("/work")
CANDIDATES = Path("/candidates")
KEPT = Path("/kept")                  # scripts a person chose to keep (read-only)
SIGN_OFFS = Path("/sign-offs")        # signed keep/revoke statements (read-only)
ALLOWED_SIGNERS = SIGN_OFFS / "allowed_signers"
CLAUDE = Path("/opt/pride-locks/bin/claude")
AGENT_RULES = Path("/opt/pride-locks/agent/instructions.md")
TASK_DIR = Path("/task")
TASK_FILE = TASK_DIR / "TASK.md"
MAX_TASK_BYTES = 64 * 1024
AGENT_TIMEOUT_SECONDS = 1800
DEFAULT_MAX_TURNS = 40
MAX_TURNS_CEILING = 200
GATEKEEPER_HOST, GATEKEEPER_PORT = "gatekeeper", 8080
# The agent sends this; the gatekeeper swaps in the real key. Not a secret.
PLACEHOLDER_KEY = "pride-locks-placeholder-not-a-real-key"
MODEL_CREDENTIAL_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN")
AGENT_PROMPT = (
    "Your task is in /task/TASK.md. Read it, then build what it asks as one "
    "reusable script, following your pride-locks rules."
)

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


def has_default_route(route_v4: str, route_v6: str) -> bool:
    """True if either routing table has a way out. Pure: takes the file texts.

    IPv4 (/proc/net/route): destination and mask both 00000000.
    IPv6 (/proc/net/ipv6_route): ::/0 on any device but lo (Linux keeps an
    "unreachable" ::/0 on lo, which goes nowhere).
    """
    for line in route_v4.splitlines()[1:]:
        fields = line.split()
        if len(fields) > 7 and fields[1] == "00000000" and fields[7] == "00000000":
            return True
    for line in route_v6.splitlines():
        fields = line.split()
        if len(fields) >= 10 and fields[0] == "0" * 32 and fields[1] == "00" and fields[9] != "lo":
            return True
    return False


def _read_or_empty(path: Path) -> str:
    return path.read_text() if path.is_file() else ""


def credentials_in(environ: dict[str, str]) -> list[str]:
    """Names of model credential variables holding anything but the placeholder. Pure."""
    return [name for name in MODEL_CREDENTIAL_VARS if environ.get(name) not in (None, "", PLACEHOLDER_KEY)]


def _gatekeeper_answers() -> tuple[bool, str]:
    connection = http.client.HTTPConnection(GATEKEEPER_HOST, GATEKEEPER_PORT, timeout=3)
    try:
        connection.request("GET", "/_health")
        status = connection.getresponse().status
    except OSError as error:
        return False, f"no answer ({type(error).__name__})"
    finally:
        connection.close()
    return status == 200, f"health check returned {status}"


def network_checks(mode: str) -> list[Check]:
    interfaces = _network_interfaces()
    if mode == "lock":
        return [Check("no network", interfaces == ["lo"], f"network interfaces: {', '.join(interfaces) or 'none'}")]
    route_out = has_default_route(_read_or_empty(Path("/proc/net/route")), _read_or_empty(Path("/proc/net/ipv6_route")))
    leaked = credentials_in(dict(os.environ))
    secrets_mounted = Path("/run/secrets").exists()
    answers, detail = _gatekeeper_answers()
    return [
        Check("no route out", not route_out, "no default route" if not route_out else "a default route exists"),
        Check("no model key in the box", not leaked and not secrets_mounted,
              "only the gatekeeper holds it" if not (leaked or secrets_mounted)
              else f"found: {', '.join(leaked + (['/run/secrets'] if secrets_mounted else []))}"),
        Check("gatekeeper answers", answers, detail),
        Check("agent installed", CLAUDE.is_file() and os.access(CLAUDE, os.X_OK), str(CLAUDE)),
        Check("agent rules readable", AGENT_RULES.is_file() and os.access(AGENT_RULES, os.R_OK),
              str(AGENT_RULES)),
    ]


def box_checks(mode: str = "lock", extra_read_only: tuple[Path, ...] = ()) -> list[Check]:
    """mode "lock": no network at all. mode "agent": a private network whose
    only neighbour is the gatekeeper. Both: same user, powers and mounts rules."""
    status = _proc_status()
    checks = [
        Check("not root", os.getuid() != 0 and os.geteuid() != 0, f"running as user {os.geteuid()}"),
        Check("no extra powers", int(status.get("CapEff", "1"), 16) == 0, f"effective capabilities {status.get('CapEff', 'unknown')}"),
        Check("can't gain powers", status.get("NoNewPrivs") == "1", f"no-new-privileges is {status.get('NoNewPrivs', 'unknown')}"),
        Check("system call filter on", status.get("Seccomp") == "2", f"seccomp mode {status.get('Seccomp', 'unknown')}"),
        *network_checks(mode),
        Check("system files read-only", _is_read_only(Path("/")), "root filesystem"),
    ]
    reads_from = TASK_DIR if mode == "agent" else INBOX
    mounts = [(reads_from, True), (OUTBOX, False), (WORK, False)] + [(p, True) for p in extra_read_only]
    for path, want_read_only in mounts:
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


def require_locked_box(mode: str = "lock", extra_read_only: tuple[Path, ...] = ()) -> bool:
    checks = box_checks(mode, extra_read_only)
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
        "PYTHONDONTWRITEBYTECODE": "1",  # ignored under -I; children also get -B
        "PYTHONHASHSEED": "0",
        "TMPDIR": str(tmp),
        "HOME": str(tmp),
    }


def run_script(script_dir: Path, manifest: dict, inbox: Path, outbox: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(script_dir / manifest["entry"]), "--inbox", str(inbox), "--outbox", str(outbox)],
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


def review(script_dir: Path, sheet_dir: Path = OUTBOX / "review") -> int:
    manifest = load_manifest(script_dir)
    # Fingerprint before anything runs, so the sign-off names the bytes reviewed
    # and not files the review itself left behind.
    hashes = file_hashes(script_dir)
    files = python_files(script_dir)
    checks = [syntax_check(files), network_import_check(files), secret_scan(script_dir)]

    tests = subprocess.run(
        [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", str(script_dir), "-t", str(script_dir), "-p", manifest["tests"]],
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

    sheet_dir.mkdir(parents=True, exist_ok=True)
    sheet = sheet_dir / f"{manifest['name']}.md"
    sheet.write_text(review_sheet(manifest, checks, hashes), encoding="utf-8")
    print_checks(f"Review of {manifest['name']} {manifest['version']}:", checks)
    print(f"Review sheet: {sheet}")
    if not all(c.passed for c in checks):
        return 1
    today = datetime.now(timezone.utc).date().isoformat()
    statement = sheet_dir / f"{manifest['name']}.sign-off.json"
    statement.write_text(signoff.statement_text(signoff.make_statement(manifest, hashes, today)), encoding="utf-8")
    print(f"To keep it, a person signs: {statement} (see tools/sign-off.sh)")
    return 0


# ── Agent ───────────────────────────────────────────────────────────────────
def agent_command(max_turns: int) -> list[str]:
    """The Claude Code command line. Pure, so the host tests can read it.

    --bare skips hooks, plugins, MCP servers and CLAUDE.md discovery; --tools
    and --allowedTools give file tools plus python3 only; dontAsk refuses
    anything else instead of asking; no session is saved.
    """
    return [
        str(CLAUDE), "-p", AGENT_PROMPT,
        "--bare",
        "--tools", "Read,Write,Edit,Glob,Grep,Bash",
        "--allowedTools", "Read", "Write", "Edit", "Glob", "Grep", "Bash(python3 *)",
        "--disallowedTools", "mcp__*", "WebFetch", "WebSearch",
        "--permission-mode", "dontAsk",
        "--add-dir", str(TASK_DIR), str(OUTBOX), str(LIBRARY),
        "--append-system-prompt-file", str(AGENT_RULES),
        "--max-turns", str(max_turns),
        "--no-session-persistence",
        "--output-format", "text",
    ]


def agent_env() -> dict[str, str]:
    """Minimal environment for the agent: nothing inherited, no real key."""
    home = WORK / "home"
    home.mkdir(parents=True, exist_ok=True)
    env = child_env()
    env.update({
        "HOME": str(home),
        "ANTHROPIC_BASE_URL": f"http://{GATEKEEPER_HOST}:{GATEKEEPER_PORT}",
        "ANTHROPIC_API_KEY": PLACEHOLDER_KEY,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
        "DISABLE_TELEMETRY": "1",
        "DISABLE_ERROR_REPORTING": "1",
    })
    return env


def parse_max_turns(args: list[str]) -> int:
    """Read an optional `--max-turns N`. Raises ValueError with a plain reason."""
    if not args:
        return DEFAULT_MAX_TURNS
    if len(args) != 2 or args[0] != "--max-turns" or not args[1].isdigit():
        raise ValueError("usage: agent [--max-turns N]")
    turns = int(args[1])
    if not 1 <= turns <= MAX_TURNS_CEILING:
        raise ValueError(f"--max-turns must be between 1 and {MAX_TURNS_CEILING}")
    return turns


def script_folders(root: Path) -> list[str]:
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []


def run_agent(max_turns: int) -> int:
    if not TASK_FILE.is_file():
        print("pride-lock: put your task in task/TASK.md first (see README.md).", file=sys.stderr)
        return 2
    if TASK_FILE.stat().st_size > MAX_TASK_BYTES:
        print(f"pride-lock: task/TASK.md is over {MAX_TASK_BYTES // 1024} KB; keep the task short.", file=sys.stderr)
        return 2
    scripts_out = OUTBOX / "scripts"
    scripts_out.mkdir(parents=True, exist_ok=True)
    before = set(script_folders(scripts_out))

    print(f"Agent working on task/TASK.md (at most {max_turns} turns)...", flush=True)
    try:
        result = subprocess.run(
            agent_command(max_turns), env=agent_env(), cwd=WORK, capture_output=True, text=True,
            timeout=AGENT_TIMEOUT_SECONDS, check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"pride-lock: the agent took longer than {AGENT_TIMEOUT_SECONDS // 60} minutes and was stopped.", file=sys.stderr)
        return 1
    (OUTBOX / "answer.md").write_text(result.stdout, encoding="utf-8")
    if result.returncode != 0:
        sys.stderr.write(result.stderr[-4000:])
        print(f"pride-lock: the agent stopped with code {result.returncode}. See journal/breaks.jsonl too.", file=sys.stderr)

    new = [name for name in script_folders(scripts_out) if name not in before]
    print("The agent's answer is in drafts/answer.md.")
    if not new:
        print("It made no new script folder in drafts/scripts/.")
    for name in new:
        print(f"New draft script: drafts/scripts/{name}. Review it before use:")
        print(f"    docker compose run --rm review review-new {name}")
    return result.returncode


# ── Reviewing what the agent made ───────────────────────────────────────────
def snapshot_candidate(name: str, candidates: Path | None = None, work: Path | None = None) -> Path:
    """Copy a candidate into scratch space, so the bytes reviewed (or run) are
    the bytes fingerprinted. Refuses links, which could point outside the folder."""
    candidates = CANDIDATES if candidates is None else candidates
    work = WORK if work is None else work
    source = find_script(name, library=candidates)
    links = sorted(str(p.relative_to(source)) for p in source.rglob("*") if p.is_symlink())
    if links:
        raise ValueError(f"{name} contains links ({', '.join(links)}); a script folder must hold plain files")
    destination = work / candidates.name / name
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
    return destination


# ── Kept scripts and their sign-offs ────────────────────────────────────────
def kept_names(kept: Path = KEPT) -> list[str]:
    if not kept.is_dir():
        return []
    return sorted(p.name for p in kept.iterdir() if p.is_dir() and SCRIPT_NAME.match(p.name))


def read_sign_offs(sign_offs: Path = SIGN_OFFS, allowed: Path = ALLOWED_SIGNERS) -> tuple[list, list[str]]:
    return signoff.read_sign_offs(sign_offs, signoff.ssh_verifier(allowed, child_env()))


def kept_verdict(script_dir: Path, sign_offs: list) -> signoff.Verdict:
    return signoff.verdict(sign_offs, script_dir.name, signoff.tree_digest(file_hashes(script_dir)))


def box_user_known() -> bool:
    """ssh-keygen refuses to start for a user id with no account in the box.
    The image has one account, uid 10001."""
    try:
        pwd.getpwuid(os.getuid())
    except KeyError:
        return False
    return True


NO_BOX_USER = (
    "kept scripts need the box's own user (10001) to check sign-offs. "
    "Unset PRIDE_LOCKS_UID and PRIDE_LOCKS_GID for this run (see README.md)"
)


def run_kept(name: str) -> int:
    """Copy the kept script into scratch space, check its sign-off against the
    copy, then run the copy. Checking the copy means a file changed after the
    check can't be what runs."""
    if not box_user_known():
        raise ValueError(NO_BOX_USER)
    if (LIBRARY / name).is_dir():
        raise ValueError(f"'{name}' is a library script; a kept script can't take its name")
    script_dir = snapshot_candidate(name, candidates=KEPT)
    manifest = load_manifest(script_dir)
    sign_offs, skipped = read_sign_offs()
    for note in skipped:
        print(f"pride-lock: skipped sign-off {note}", file=sys.stderr)
    decision = kept_verdict(script_dir, sign_offs)
    if not decision.may_run:
        print(f"pride-lock: {name} won't run: {decision.state}, {decision.detail}.", file=sys.stderr)
        return 1
    print(f"{name}: {decision.detail}")
    result = run_script(script_dir, manifest, INBOX, OUTBOX / name)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return result.returncode


def list_scripts() -> int:
    for script_dir in sorted(p for p in LIBRARY.iterdir() if p.is_dir()):
        manifest = load_manifest(script_dir)
        print(f"{manifest['name']} {manifest['version']}: {manifest['purpose']}")
    names = kept_names()
    if not names:
        return 0
    if not box_user_known():
        print(f"\nKept scripts: {', '.join(names)} ({NO_BOX_USER})")
        return 0
    sign_offs, skipped = read_sign_offs()
    print("\nKept scripts:")
    for name in names:
        # A look only: run re-checks a scratch copy before it runs anything.
        try:
            decision = kept_verdict(KEPT / name, sign_offs)
            print(f"{name}: {'may run' if decision.may_run else 'will not run'} ({decision.state}: {decision.detail})")
        except OSError as error:
            print(f"{name}: will not run ({error.strerror})")
    for note in skipped:
        print(f"skipped sign-off {note}")
    return 0


# ── Command line ────────────────────────────────────────────────────────────
USAGE = (
    "usage: pride-lock {check-box | check-agent-box | list | run SCRIPT | review SCRIPT"
    " | agent [--max-turns N] | review-new NAME}"
)


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0 if argv else 2
    command, args = argv[0], argv[1:]

    if command in ("check-box", "check-agent-box"):
        checks = box_checks("agent" if command == "check-agent-box" else "lock")
        print_checks("Box checks:", checks)
        return 0 if all(c.passed for c in checks) else 1
    if command == "list":
        return list_scripts()
    if command == "agent":
        try:
            max_turns = parse_max_turns(args)
        except ValueError as error:
            print(f"pride-lock: {error}", file=sys.stderr)
            return 2
        return run_agent(max_turns) if require_locked_box("agent") else 1
    if command == "review-new" and len(args) == 1:
        if not require_locked_box("lock", extra_read_only=(CANDIDATES,)):
            return 1
        try:
            return review(snapshot_candidate(args[0]), sheet_dir=OUTBOX)
        except ValueError as error:
            print(f"pride-lock: {error}", file=sys.stderr)
            return 2
    if command not in ("run", "review") or len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    if command == "run" and SCRIPT_NAME.match(args[0]) and not (LIBRARY / args[0]).is_dir() \
            and (KEPT / args[0]).is_dir():
        if not require_locked_box("lock", extra_read_only=(KEPT, SIGN_OFFS)):
            return 1
        try:
            return run_kept(args[0])
        except ValueError as error:
            print(f"pride-lock: {error}", file=sys.stderr)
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
