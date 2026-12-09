"""phish-check: list the warning signs of phishing in saved emails.

Part of pride-locks (Secure Pride). Deterministic by design: the same inbox
gives the same report, byte for byte. No network, no model, no third-party
packages, no clock in the output.

Usage:
    python -I phish_check.py --inbox DIR --outbox DIR

Reads every *.eml file in --inbox (sorted by name). Writes report.md and
report.json to --outbox. Side effects: creates --outbox if missing and
overwrites those two files there; nothing else.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

TOOL_NAME = "phish-check"
TOOL_VERSION = "0.1.0"

# Results that mean "this check did not pass". "none" counts: an unsigned
# message can't be traced to the domain it claims.
AUTH_FAILURES = {"fail", "softfail", "none", "neutral", "temperror", "permerror"}
AUTH_SEVERITY = {"dmarc": "high", "spf": "medium", "dkim": "medium"}

# Second-level endings where the registrable domain has three labels.
# A small, explicit list on purpose: see the manifest's "limits".
THREE_LABEL_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "org.au", "net.au",
    "co.nz", "org.nz", "co.jp", "com.br", "com.mx", "co.za", "co.in",
}

DOMAIN_IN_TEXT = re.compile(
    r"(?:https?://)?((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})\b",
    re.IGNORECASE,
)
URL_IN_TEXT = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
AUTH_RESULT = re.compile(r"\b(spf|dkim|dmarc)\s*=\s*([a-z]+)", re.IGNORECASE)
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]+")
SEVERITY_ORDER = {"high": 0, "medium": 1, "info": 2}


# ── Data ────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Finding:
    severity: str  # "high" | "medium" | "info"
    check: str
    detail: str


@dataclass
class MessageReport:
    file: str
    subject: str
    sender: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        if any(f.severity == "high" for f in self.findings):
            return "likely phishing"
        if any(f.severity == "medium" for f in self.findings):
            return "suspicious"
        return "no warning signs found"


# ── Small pure helpers ──────────────────────────────────────────────────────
def clean_text(value: object, limit: int = 200) -> str:
    """One line, no control characters, bounded length. Untrusted input."""
    text = CONTROL_CHARS.sub(" ", str(value or "")).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def base_domain(host: str) -> str:
    """Registrable part of a host name, lower-cased, no trailing dot."""
    labels = [label for label in host.lower().strip(".").split(".") if label]
    if len(labels) <= 2:
        return ".".join(labels)
    if ".".join(labels[-2:]) in THREE_LABEL_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True


def has_punycode(host: str) -> bool:
    return any(label.startswith("xn--") for label in host.lower().split("."))


def domain_of_address(address: str) -> str:
    _, _, domain = address.rpartition("@")
    return domain.lower().strip(" >")


# ── Body links ──────────────────────────────────────────────────────────────
class _LinkCollector(HTMLParser):
    """Collects (visible text, href) pairs from HTML. Never fetches anything."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        self._href = dict(attrs).get("href") or ""
        self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or self._href is None:
            return
        self.links.append(("".join(self._text).strip(), self._href.strip()))
        self._href = None


def extract_links(message: EmailMessage) -> list[tuple[str, str]]:
    """(visible text, target URL) for every link in every text part."""
    links: list[tuple[str, str]] = []
    for part in message.walk():
        content_type = part.get_content_type()
        if content_type not in ("text/html", "text/plain"):
            continue
        try:
            body = part.get_content()
        except (LookupError, ValueError):
            continue
        if content_type == "text/html":
            collector = _LinkCollector()
            collector.feed(body)
            links.extend(collector.links)
        else:
            links.extend(("", url) for url in URL_IN_TEXT.findall(body))
    return links


def check_links(links: list[tuple[str, str]]) -> list[Finding]:
    findings: list[Finding] = []
    for text, href in links:
        host = (urlsplit(href).hostname or "") if href.lower().startswith(("http://", "https://")) else ""
        if not host:
            continue
        if is_ip_address(host):
            findings.append(Finding("medium", "link-to-ip", f"A link goes to a bare IP address ({host}) instead of a named site."))
        if has_punycode(host):
            findings.append(Finding("medium", "punycode-link", f"A link goes to {host}, a name written in a form often used for look-alike letters."))
        shown = DOMAIN_IN_TEXT.search(text)
        if shown and not is_ip_address(host) and base_domain(shown.group(1)) != base_domain(host):
            findings.append(Finding(
                "high", "link-text-mismatch",
                f"A link shows {clean_text(shown.group(1), 80)} but actually goes to {host}.",
            ))
    return findings


# ── Header checks ───────────────────────────────────────────────────────────
def check_authentication(message: EmailMessage) -> list[Finding]:
    headers = message.get_all("Authentication-Results") or []
    if not headers:
        return [Finding("info", "no-auth-results", "The message carries no sender checks (SPF, DKIM, DMARC), so it can't be traced to the sender's domain.")]
    results: dict[str, str] = {}
    for header in headers:
        for method, result in AUTH_RESULT.findall(str(header)):
            results.setdefault(method.lower(), result.lower())
    findings = []
    for method in ("dmarc", "spf", "dkim"):
        result = results.get(method)
        if result in AUTH_FAILURES:
            findings.append(Finding(
                AUTH_SEVERITY[method], f"{method}-{result}",
                f"The {method.upper()} sender check result is '{result}': the message may not come from the domain it claims.",
            ))
    return findings


def check_sender(message: EmailMessage) -> tuple[str, list[Finding]]:
    """Returns (sender as shown, findings) for From and Reply-To."""
    findings: list[Finding] = []
    try:
        from_header = message["From"]
        addresses = from_header.addresses if from_header is not None else ()
    except (IndexError, ValueError, AttributeError):
        addresses = ()
    if not addresses:
        return "", [Finding("medium", "unreadable-from", "The From line is missing or can't be read.")]

    sender = addresses[0]
    from_domain = (sender.domain or "").lower()
    shown = f"{sender.display_name} <{sender.addr_spec}>" if sender.display_name else sender.addr_spec

    if "@" in (sender.display_name or ""):
        named_domain = domain_of_address(sender.display_name)
        if named_domain and base_domain(named_domain) != base_domain(from_domain):
            findings.append(Finding(
                "high", "display-name-spoof",
                f"The sender's name shows an address at {clean_text(named_domain, 80)}, but the mail really comes from {from_domain}.",
            ))
    if has_punycode(from_domain):
        findings.append(Finding("medium", "punycode-sender", f"The sender's domain {from_domain} is written in a form often used for look-alike letters."))

    try:
        reply_header = message["Reply-To"]
        reply_addresses = reply_header.addresses if reply_header is not None else ()
    except (IndexError, ValueError, AttributeError):
        reply_addresses = ()
    for reply in reply_addresses:
        reply_domain = (reply.domain or "").lower()
        if reply_domain and base_domain(reply_domain) != base_domain(from_domain):
            findings.append(Finding(
                "medium", "reply-to-mismatch",
                f"Replies would go to {reply_domain}, not to the sender's domain {from_domain}.",
            ))
    return clean_text(shown), findings


# ── One message, then the whole inbox ───────────────────────────────────────
def check_message(raw: bytes, file_name: str) -> MessageReport:
    message = BytesParser(policy=policy.default).parsebytes(raw)
    sender, sender_findings = check_sender(message)
    report = MessageReport(
        file=file_name,
        subject=clean_text(message.get("Subject", "")),
        sender=sender,
    )
    report.findings = sender_findings + check_authentication(message) + check_links(extract_links(message))
    report.findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.check, f.detail))
    return report


def check_inbox(inbox: Path) -> list[MessageReport]:
    return [check_message(path.read_bytes(), path.name) for path in sorted(inbox.glob("*.eml"))]


# ── Output ──────────────────────────────────────────────────────────────────
def to_json(reports: list[MessageReport]) -> str:
    payload = {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "messages": [
            {**asdict(r), "verdict": r.verdict, "findings": [asdict(f) for f in r.findings]}
            for r in reports
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def to_markdown(reports: list[MessageReport]) -> str:
    flagged = sum(1 for r in reports if r.findings and r.verdict != "no warning signs found")
    lines = [
        "# Phishing check",
        "",
        f"{len(reports)} message(s) checked. {flagged} {'shows' if flagged == 1 else 'show'} warning signs.",
        "",
        "This report lists warning signs. It can't prove a message is safe. Don't open links or attachments in a flagged message; ask the person it claims to be from, using contact details you already have.",
        "",
    ]
    for r in reports:
        lines += [f"## {r.file}: {r.verdict}", "", f"- From: {r.sender or 'unknown'}", f"- Subject: {r.subject or '(none)'}"]
        lines += [f"- {f.severity.upper()}: {f.detail}" for f in r.findings] or ["- No warning signs found."]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inbox", type=Path, required=True)
    parser.add_argument("--outbox", type=Path, required=True)
    args = parser.parse_args(argv)

    if not args.inbox.is_dir():
        print(f"{TOOL_NAME}: inbox folder not found: {args.inbox}", file=sys.stderr)
        return 2
    reports = check_inbox(args.inbox)
    args.outbox.mkdir(parents=True, exist_ok=True)
    (args.outbox / "report.json").write_text(to_json(reports), encoding="utf-8")
    (args.outbox / "report.md").write_text(to_markdown(reports), encoding="utf-8")
    print(f"{TOOL_NAME}: checked {len(reports)} message(s); report in {args.outbox}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
