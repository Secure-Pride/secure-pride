"""Fetch the pinned Claude Code binary at image build time, and check it.

Reads the pin file (version, npm package and sha512 for each CPU type),
downloads that package's tarball from the npm registry over HTTPS, checks its
sha512 against the pin, and extracts only package/claude. Any mismatch stops
the build. Runs only inside `docker build`.

Usage: python -I fetch_claude.py --pin claude-pin.json --arch amd64 --out /fetch/claude
Side effects: one HTTPS download to a temporary file; writes OUT. Stdlib only.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

REGISTRY = "https://registry.npmjs.org"
MAX_DOWNLOAD_BYTES = 1024 * 1024 * 1024
MEMBER = "package/claude"


def tarball_url(package: str, version: str) -> str:
    """npm's tarball address: /@scope/name/-/name-VERSION.tgz"""
    if not package.startswith("@anthropic-ai/") or "/" in package.split("/", 1)[1]:
        raise ValueError(f"unexpected package name {package!r}")
    return f"{REGISTRY}/{package}/-/{package.split('/', 1)[1]}-{version}.tgz"


def integrity_matches(digest: bytes, integrity: str) -> bool:
    algorithm, _, expected = integrity.partition("-")
    return algorithm == "sha512" and base64.b64encode(digest).decode() == expected


def download(url: str, destination: Path) -> bytes:
    """Stream url to destination, returning its sha512 digest."""
    sha = hashlib.sha512()
    total = 0
    with urllib.request.urlopen(url, timeout=120) as response, destination.open("wb") as out:  # noqa: S310 (fixed https URL)
        while chunk := response.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_DOWNLOAD_BYTES:
                raise ValueError("download is larger than expected")
            sha.update(chunk)
            out.write(chunk)
    return sha.digest()


def extract_binary(tarball: Path, out: Path) -> None:
    with tarfile.open(tarball, "r:gz") as archive:
        member = archive.getmember(MEMBER)
        if not member.isfile():
            raise ValueError(f"{MEMBER} is not a plain file")
        source = archive.extractfile(member)
        with out.open("wb") as target:
            shutil.copyfileobj(source, target)
    out.chmod(0o755)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pin", type=Path, required=True)
    parser.add_argument("--arch", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    pin = json.loads(args.pin.read_text(encoding="utf-8"))
    platform = pin["platforms"].get(args.arch)
    if platform is None:
        print(f"fetch_claude: no pinned build for CPU type {args.arch!r}", file=sys.stderr)
        return 1
    url = tarball_url(platform["package"], pin["version"])
    with tempfile.TemporaryDirectory() as tmp:
        tarball = Path(tmp) / "claude.tgz"
        digest = download(url, tarball)
        if not integrity_matches(digest, platform["integrity"]):
            print(f"fetch_claude: {url} does not match the pinned sha512; refusing it", file=sys.stderr)
            return 1
        extract_binary(tarball, args.out)
    print(f"fetch_claude: {platform['package']} {pin['version']} checked and extracted")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
