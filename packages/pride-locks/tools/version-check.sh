#!/usr/bin/env bash
# version-check.sh: keeps the pride-locks version in one story.
#
# Checks that README.md states exactly one version, that it is a semantic
# version (MAJOR.MINOR.PATCH), and that CHANGELOG.md has an "Unreleased"
# section and a section for that version. With an argument, also checks the
# README version equals it (the release workflow passes the tag's version).
#
# Usage: tools/version-check.sh [expected-version]
# Run from packages/pride-locks. Reads files only; changes nothing.
set -euo pipefail

readonly README="README.md"
readonly CHANGELOG="CHANGELOG.md"
readonly SEMVER='[0-9]+\.[0-9]+\.[0-9]+'

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

[[ -f "$README" ]] || fail "no $README here; run this from packages/pride-locks"
[[ -f "$CHANGELOG" ]] || fail "no $CHANGELOG here; run this from packages/pride-locks"

# ── The version the README states ──────────────────────────────────────────
# (No mapfile or arrays: macOS ships bash 3.2.)
stated="$(grep -oE "Version ${SEMVER}," "$README" | sed -E 's/^Version //; s/,$//' || true)"
count="$(printf '%s\n' "$stated" | grep -c . || true)"
[[ "$count" -eq 1 ]] \
  || fail "$README should state one version as 'Version X.Y.Z,'; found ${count}"
version="$stated"
echo "ok: $README states version $version"

# ── An expected version, if given (the release tag) ────────────────────────
if [[ $# -ge 1 ]]; then
  expected="$1"
  [[ "$expected" =~ ^${SEMVER}$ ]] || fail "'$expected' is not a version like 1.2.3"
  [[ "$version" == "$expected" ]] || fail "$README says $version, but the release is $expected"
  echo "ok: matches the release version $expected"
fi

# ── The changelog ───────────────────────────────────────────────────────────
grep -qE '^## \[Unreleased\]' "$CHANGELOG" \
  || fail "$CHANGELOG has no '## [Unreleased]' section for changes not yet released"
grep -qE "^## \[${version//./\\.}\]" "$CHANGELOG" \
  || fail "$CHANGELOG has no '## [$version]' section"
echo "ok: $CHANGELOG has sections for Unreleased and $version"
