# syntax=docker/dockerfile:1.7
#
# pride-locks: a locked box for one job. See README.md.
# Builds on mazze93/secure-container-template (same base, same uid 10001).
# The base is pinned by digest so the same source gives the same image;
# Dependabot (docker ecosystem) proposes digest bumps as PRs.
#
# Stages (compose.yaml picks one with `target`):
#   lock        the locked box for scripts (the default, built last)
#   gatekeeper  holds the model key; the agent's one way out
#   agent       the lock plus Claude Code, pinned and checked. Build it on
#               your own machine only: never push it to a public registry,
#               because the Claude Code binary is not ours to redistribute.

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS base

LABEL org.opencontainers.image.title="pride-locks" \
      org.opencontainers.image.description="A locked box where one job runs with no network and leaves reviewed, reusable scripts." \
      org.opencontainers.image.source="https://github.com/Secure-Pride/secure-pride" \
      org.opencontainers.image.licenses="Apache-2.0"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=0

# The lock runs standard-library Python only, so the package installer and
# its bundled copies go: less code in the box, nothing to patch (Trivy flagged
# a setuptools copy vendored with pip in the base image).
RUN python -m pip uninstall --yes --quiet pip \
 && rm -rf /usr/local/lib/python3.15/ensurepip /usr/local/bin/pip* /usr/local/bin/idle* \
 && ! python -c "import importlib.util as u, sys; sys.exit(0 if (u.find_spec('pip') or u.find_spec('setuptools')) else 1)"

# Debian security fixes released after the pinned base was built. Trivy found
# one in December 2026 (shadow-utils, the passwd and login.defs packages).
# Upgrading here means every stage carries the fix, at the cost of the image
# depending on the Debian mirror's state on the day it is built.
RUN apt-get update \
 && apt-get upgrade --yes --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

# ── Fetch Claude Code (build-time only; nothing from here but the binary) ────
FROM base AS fetch-claude
ARG TARGETARCH
COPY --chmod=0644 agent/claude-pin.json agent/fetch_claude.py /fetch/
RUN python -I /fetch/fetch_claude.py --pin /fetch/claude-pin.json --arch "${TARGETARCH:?BuildKit sets TARGETARCH}" --out /fetch/claude

# ── Gatekeeper ──────────────────────────────────────────────────────────────
FROM base AS gatekeeper
RUN groupadd --gid 10002 gate \
 && useradd --uid 10002 --gid 10002 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin gate \
 && mkdir -p /journal && chown gate:gate /journal
COPY --chmod=0644 gatekeeper/gatekeeper.py gatekeeper/kintsugi.py gatekeeper/redact.py gatekeeper/policy.toml gatekeeper/LICENSE-kintsugi /opt/pride-locks/gatekeeper/
RUN chmod 0755 /opt/pride-locks /opt/pride-locks/gatekeeper
USER 10002:10002
EXPOSE 8080
ENTRYPOINT ["python", "-I", "/opt/pride-locks/gatekeeper/gatekeeper.py"]

# ── The box (shared by lock and agent) ──────────────────────────────────────
FROM base AS box
# ssh-keygen checks the signed sign-offs on kept scripts (ssh-keygen -Y verify).
# The box holds no keys; signing happens on the reviewer's own machine.
RUN apt-get update \
 && apt-get install --yes --no-install-recommends openssh-client \
 && rm -rf /var/lib/apt/lists/*
RUN groupadd --gid 10001 lock \
 && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /work --shell /usr/sbin/nologin lock \
 && mkdir -p /inbox /outbox /work /candidates /kept /sign-offs \
 && chown lock:lock /outbox /work

# Code and the script library are owned by root and read-only to the lock user.
COPY --chmod=0755 lock/run.py /opt/pride-locks/lock/run.py
COPY --chmod=0644 lock/signoff.py /opt/pride-locks/lock/signoff.py
COPY --chmod=0644 scripts/ /opt/pride-locks/scripts/
RUN find /opt/pride-locks -type d -exec chmod 0755 {} +

USER 10001:10001
WORKDIR /work

ENTRYPOINT ["python", "-I", "/opt/pride-locks/lock/run.py"]
CMD ["check-box"]

# ── Agent: the box plus Claude Code ─────────────────────────────────────────
FROM box AS agent
COPY --from=fetch-claude --chmod=0755 /fetch/claude /opt/pride-locks/bin/claude
COPY --chmod=0644 agent/instructions.md /opt/pride-locks/agent/instructions.md
# COPY --chmod also sets the mode of the folders it creates, which would leave
# /opt/pride-locks/agent unreadable (0644, no search bit) to the lock user.
USER root
RUN chmod 0755 /opt/pride-locks/agent /opt/pride-locks/bin
USER 10001:10001
CMD ["agent"]

# ── Lock: the default target ────────────────────────────────────────────────
FROM box AS lock
