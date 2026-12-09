"""pride-locks redaction: take secrets out of what the agent sends to the model.

The agent reads the inbox and its own drafts, so a key, token or card number
sitting in an email can end up inside a model request. The gatekeeper passes
every request body through redact() before it leaves the box, and replaces
each match with a plain marker such as [redacted:credentials].

What this does not do: it can't spot a secret it has no pattern for, and it
can't recognise sensitive facts written as ordinary words (health, gender,
sexual orientation, where someone lives). Keep those out of the inbox.

Pure functions, standard library only. No value that was taken out is kept,
logged or returned; only counts by group.
"""

from __future__ import annotations

import json
import re
from collections import Counter

# ── Patterns ────────────────────────────────────────────────────────────────
# The credential labels match the review's SECRET_PATTERNS in lock/run.py, so a
# secret the review would refuse in a script is also taken out of a request.
# tests/test_redact.py fails if the two lists drift apart.
#
# Patterns run on decoded text (each JSON string after parsing), so an escape
# like \n in the raw request can't hide a key from the word boundaries. A
# private key block with no END line is taken out up to 16 KB past its start.
CREDENTIAL_PATTERNS: dict[str, re.Pattern[str]] = {
    "private key": re.compile(
        r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"
        r"(?:(?!-----END)[\s\S]){0,16384}"
        r"(?:-----END (?:[A-Z]+ )?PRIVATE KEY-----)?"
    ),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\b(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    "Slack token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    "Anthropic API key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"),
    "OpenAI-style API key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
}

# 13 to 19 digits, optionally split by single spaces or dashes, starting with
# 2 to 6 as card numbers do. A match only counts if it also passes the Luhn
# check, which cuts out most dates, ids and timestamps (those start with 1).
CARD_CANDIDATE = re.compile(r"(?<![0-9])[2-6](?:[ -]?[0-9]){12,18}(?![0-9])")

# Plain addresses only. Opt-in, because many useful scripts (a phishing
# checker, for one) need to see the addresses in an email.
EMAIL_ADDRESS = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+")

GROUPS = ("credentials", "card-numbers", "email-addresses")


def marker(group: str) -> str:
    return f"[redacted:{group}]"


# ── Matching ────────────────────────────────────────────────────────────────
def luhn_ok(digits: str) -> bool:
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = int(char)
        if position % 2 == 1:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def _replace_cards(text: str, counts: Counter[str]) -> str:
    def swap(match: re.Match[str]) -> str:
        digits = re.sub(r"[ -]", "", match.group(0))
        if 13 <= len(digits) <= 19 and luhn_ok(digits):
            counts["card-numbers"] += 1
            return marker("card-numbers")
        return match.group(0)
    return CARD_CANDIDATE.sub(swap, text)


def _replace(pattern: re.Pattern[str], group: str, text: str, counts: Counter[str]) -> str:
    replaced, n = pattern.subn(marker(group), text)
    counts[group] += n
    return replaced


def redact_text(text: str, groups: tuple[str, ...] | list[str]) -> tuple[str, Counter[str]]:
    """Return text with every match in the chosen groups replaced, and counts."""
    counts: Counter[str] = Counter()
    if "credentials" in groups:
        for pattern in CREDENTIAL_PATTERNS.values():
            text = _replace(pattern, "credentials", text, counts)
    if "card-numbers" in groups:
        text = _replace_cards(text, counts)
    if "email-addresses" in groups:
        text = _replace(EMAIL_ADDRESS, "email-addresses", text, counts)
    return text, +counts  # drop zero counts


class RedactionError(ValueError):
    """Redacting would have broken the request, so it must not be sent."""


def _redact_json(value: object, groups: tuple[str, ...] | list[str], counts: Counter[str]) -> object:
    """Redact every string in a parsed JSON value: object keys too."""
    if isinstance(value, str):
        text, found = redact_text(value, groups)
        counts.update(found)
        return text
    if isinstance(value, list):
        return [_redact_json(item, groups, counts) for item in value]
    if isinstance(value, dict):
        return {_redact_json(k, groups, counts): _redact_json(v, groups, counts) for k, v in value.items()}
    return value


def redact(body: bytes, groups: tuple[str, ...] | list[str]) -> tuple[bytes, dict[str, int]]:
    """Redact a request body.

    A JSON body is parsed and each string is redacted after decoding, then the
    body is written out again. Other text is redacted as it is. A body with
    nothing to take out is passed on byte for byte. Fails closed: a body that
    isn't UTF-8 is refused rather than sent unchecked."""
    if not groups or not body:
        return body, {}
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as error:
        raise RedactionError("the request body isn't UTF-8 text, so it couldn't be checked") from error
    try:
        parsed = json.loads(text)
    except ValueError:
        redacted, counts = redact_text(text, groups)
        return (redacted.encode("utf-8"), dict(counts)) if counts else (body, {})
    counts: Counter[str] = Counter()
    cleaned = _redact_json(parsed, groups, counts)
    if not counts:
        return body, {}
    return json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), dict(+counts)
