"""Kintsugi breaker for the gatekeeper: hard limits that stop the run, and a
journal of every break.

Adapted from vaultrag/kintsugi.py in mazze93/ollama-vault-rag (commit 50e7409),
MIT License, Copyright (c) 2026 Mazze; the full notice is in LICENSE-kintsugi.
Changes from the original: the limits count model requests instead of wiki
pages; an RLock makes it safe across the gatekeeper's threads; once tripped it
stays tripped, so every later request is refused until a person restarts it.

The idea, kept from the original:
- Hard limits stop the run. Nothing is trimmed quietly so a job can continue.
- Breaks are written down as evidence, with what caused them.
- A refused request never counts as sent.

Side effect: appends JSON lines to log_path. No network.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class BreakerTripped(RuntimeError):
    """A hard limit was reached. The run stops here, by design."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Breaker:
    """Counts model requests against hard limits and journals every break.

    record() is for damage the run survives (write it down, keep going).
    trip() is for limits (write it down, stop, stay stopped).
    """

    log_path: Path
    max_requests: int
    max_request_bytes: int
    max_total_request_bytes: int

    requests: int = 0
    total_request_bytes: int = 0
    tripped: bool = False
    breaks: list[dict[str, Any]] = field(default_factory=list)
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    # ── Break journal ───────────────────────────────────────────────────────
    def record(self, kind: str, detail: str, **context: Any) -> None:
        """Journal a break the run survives."""
        entry = {"ts": now(), "kind": kind, "detail": detail, **context}
        with self._lock:
            self.breaks.append(entry)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, default=str) + "\n")

    def trip(self, limit: str, detail: str) -> None:
        """Journal a limit being reached, then stop for good."""
        with self._lock:
            self.tripped = True
            self.record("breaker", f"{limit}: {detail}", fatal=True)
        raise BreakerTripped(
            f"Stopped on {limit}: {detail}. The break is written to {self.log_path}. "
            "Read it before raising the limit: the limit usually caught something real."
        )

    # ── Limits ──────────────────────────────────────────────────────────────
    def count_request(self, size_bytes: int, path: str) -> None:
        """Count one request before it is sent. Raises BreakerTripped instead."""
        with self._lock:
            if self.tripped:
                raise BreakerTripped("Already stopped by an earlier limit. Restart the gatekeeper to go on.")
            if size_bytes > self.max_request_bytes:
                self.trip("max_request_bytes", f"{path} sent {size_bytes} bytes > {self.max_request_bytes}")
            if self.requests + 1 > self.max_requests:
                self.trip("max_requests", f"request {self.requests + 1} > {self.max_requests}")
            if self.total_request_bytes + size_bytes > self.max_total_request_bytes:
                self.trip(
                    "max_total_request_bytes",
                    f"{self.total_request_bytes + size_bytes} bytes > {self.max_total_request_bytes}",
                )
            self.requests += 1
            self.total_request_bytes += size_bytes

    # ── Summary ─────────────────────────────────────────────────────────────
    def summary(self) -> str:
        with self._lock:
            if not self.breaks:
                return "no breaks"
            kinds: dict[str, int] = {}
            for entry in self.breaks:
                kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
            parts = ", ".join(f"{k}×{v}" for k, v in sorted(kinds.items()))
            return f"{len(self.breaks)} break(s): {parts}"
