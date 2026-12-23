#!/usr/bin/env bash
# start.sh: get the ready-made pride-locks box in one command.
#
# 1. Checks that Docker and cosign are installed and Docker is running.
# 2. Checks the published box's signature: it must have been built by this
#    repository's release workflow for this exact version.
# 3. Downloads the box by the digest that was checked, so what runs is
#    exactly what was signed.
# 4. Runs the box's own lock checks (check-box).
# 5. Prints the one line to paste so later commands use the checked box.
#
# It never builds anything and never skips the signature check. If any step
# fails it stops, says what went wrong in plain words, and exits 1.
#
# Usage: tools/start.sh            (the version this README describes)
#        tools/start.sh 0.1.0      (a specific version)
# Run from packages/pride-locks. Mac and Linux. Side effects: downloads one
# image and runs it once, locked, with the settings in compose.yaml.
set -euo pipefail

readonly REPO="Secure-Pride/secure-pride"
readonly IMAGE="ghcr.io/secure-pride/pride-locks"
readonly WORKFLOW=".github/workflows/pride-locks-release.yml"
readonly ISSUER="https://token.actions.githubusercontent.com"
readonly SEMVER='[0-9]+\.[0-9]+\.[0-9]+'

step() { printf '\n%s\n' "$1"; }
ok() { printf '  OK: %s\n' "$1"; }
stop() {
  printf '  STOP: %s\n' "$1" >&2
  [[ $# -ge 2 ]] && printf '  What to do: %s\n' "$2" >&2
  exit 1
}

# ── Which version ──────────────────────────────────────────────────────────
version_from_readme() {
  [[ -f README.md ]] || stop "this isn't the pride-locks folder." "Open a terminal in packages/pride-locks and run tools/start.sh again."
  grep -oE "Version ${SEMVER}," README.md | head -n 1 | sed -E 's/^Version //; s/,$//'
}

version="${1:-$(version_from_readme)}"
[[ "$version" =~ ^${SEMVER}$ ]] || stop "'$version' isn't a version like 0.1.0."
readonly version
readonly ref="${IMAGE}:${version}"
readonly identity="https://github.com/${REPO}/${WORKFLOW}@refs/tags/pride-locks-v${version}"

echo "pride-locks ${version}: getting the ready-made box."

# ── 1. Tools ────────────────────────────────────────────────────────────────
step "Step 1 of 4: checking your tools"
command -v docker >/dev/null 2>&1 \
  || stop "Docker isn't installed." "Install Docker Desktop (Mac) or Docker Engine with Compose (Linux), then run this again."
docker info >/dev/null 2>&1 \
  || stop "Docker is installed but isn't running." "Start Docker Desktop, or the Docker service on Linux, then run this again."
docker compose version >/dev/null 2>&1 \
  || stop "Docker Compose isn't available." "Install the Docker Compose plugin, then run this again."
command -v cosign >/dev/null 2>&1 \
  || stop "cosign isn't installed. It checks that the box really comes from Secure Pride." "Install it from https://docs.sigstore.dev/cosign/system_config/installation/ then run this again."
ok "Docker is running, and Compose and cosign are installed."

# ── 2. Signature ────────────────────────────────────────────────────────────
step "Step 2 of 4: checking the signature on ${ref}"
if ! verified="$(cosign verify "$ref" \
      --certificate-identity "$identity" \
      --certificate-oidc-issuer "$ISSUER" 2>/dev/null)"; then
  stop "the signature check failed. The box may not exist for this version, or it wasn't signed by Secure Pride's release." "Don't use this image. Check the version number, or build the box yourself (see Set it up in the README)."
fi

# Every signature cosign accepted must name the same image digest.
# (No mapfile or arrays: macOS ships bash 3.2.)
digests="$(printf '%s' "$verified" \
  | grep -oE '"docker-manifest-digest": *"sha256:[0-9a-f]{64}"' \
  | grep -oE 'sha256:[0-9a-f]{64}' | sort -u || true)"
count="$(printf '%s\n' "$digests" | grep -c . || true)"
[[ "$count" -eq 1 ]] \
  || stop "the signature check didn't name exactly one image (found ${count})." "Don't use this image. Please report this to Secure Pride."
readonly digest="$digests"
readonly pinned="${IMAGE}@${digest}"
ok "Signed by ${REPO}'s release for pride-locks-v${version}."
ok "Image fingerprint: ${digest}"

# ── 3. Download ─────────────────────────────────────────────────────────────
step "Step 3 of 4: downloading the checked box"
docker pull --quiet "$pinned" >/dev/null \
  || stop "the download failed." "Check your internet connection, then run this again."
ok "Downloaded by its fingerprint, so it is exactly the image that was checked."

# ── 4. Lock checks ──────────────────────────────────────────────────────────
step "Step 4 of 4: checking the box is locked"
if ! PRIDE_LOCKS_IMAGE="$pinned" docker compose run --rm lock check-box; then
  stop "the box's own lock checks failed (see the FAIL lines above)." "Read 'If something goes wrong' in the README."
fi
ok "Every lock check passed."

# ── Next ────────────────────────────────────────────────────────────────────
cat <<EOF

Done. The signed box is ready.

Paste this line into the same terminal, so the commands in the README use the box you just checked:

  export PRIDE_LOCKS_IMAGE=${pinned}

Then try it, for example:

  docker compose run --rm lock list
EOF
