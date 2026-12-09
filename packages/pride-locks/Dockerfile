# syntax=docker/dockerfile:1.7
#
# pride-locks: a locked box for one job. See README.md.
# Builds on mazze93/secure-container-template (same base, same uid 10001).
# The base is pinned by digest so the same source gives the same image;
# Dependabot (docker ecosystem) proposes digest bumps as PRs.

FROM python:3.15-slim@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381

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

RUN groupadd --gid 10001 lock \
 && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /work --shell /usr/sbin/nologin lock \
 && mkdir -p /inbox /outbox /work \
 && chown lock:lock /outbox /work

# Code and the script library are owned by root and read-only to the lock user.
COPY --chmod=0755 lock/run.py /opt/pride-locks/lock/run.py
COPY --chmod=0644 scripts/ /opt/pride-locks/scripts/
RUN find /opt/pride-locks -type d -exec chmod 0755 {} +

USER 10001:10001
WORKDIR /work

ENTRYPOINT ["python", "-I", "/opt/pride-locks/lock/run.py"]
CMD ["check-box"]
