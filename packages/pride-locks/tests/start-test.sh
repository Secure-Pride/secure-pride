#!/usr/bin/env bash
# start-test.sh: tests tools/start.sh with stand-in docker and cosign.
#
# Needs no Docker, no network and no real image. Each case puts small stub
# programs first on PATH, runs start.sh, and checks what it printed and which
# commands it ran. Run from packages/pride-locks.
set -euo pipefail

readonly START="$PWD/tools/start.sh"
D1="sha256:$(printf 'a%.0s' {1..64})"
D2="sha256:$(printf 'b%.0s' {1..64})"
readonly D1 D2
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
failures=0

# ── Stubs ───────────────────────────────────────────────────────────────────
# Each stub logs its arguments to $LOG; its behavior comes from env vars.
make_stubs() {
  local bin="$1"
  mkdir -p "$bin"
  cat > "$bin/docker" <<'STUB'
#!/usr/bin/env bash
echo "docker $* PRIDE_LOCKS_IMAGE=${PRIDE_LOCKS_IMAGE:-}" >> "$LOG"
case "$1 ${2:-}" in
  "info "*) [[ "${DOCKER_DOWN:-0}" == 1 ]] && exit 1; exit 0 ;;
  "compose version") exit 0 ;;
  "compose run") echo "  [PASS] stub check"; [[ "${CHECKBOX_FAIL:-0}" == 1 ]] && exit 1; exit 0 ;;
  "pull "*) exit 0 ;;
esac
exit 0
STUB
  cat > "$bin/cosign" <<'STUB'
#!/usr/bin/env bash
echo "cosign $*" >> "$LOG"
[[ "${VERIFY_FAIL:-0}" == 1 ]] && exit 1
printf '%s\n' "${VERIFY_OUT:?}"
STUB
  chmod 755 "$bin/docker" "$bin/cosign"
}

# run_case NAME EXPECTED_EXIT [ENV=VALUE...]: runs start.sh 0.1.0 in a copy.
run_case() {
  local name="$1" want="$2"; shift 2
  local dir="$work/$name"
  mkdir -p "$dir"
  make_stubs "$dir/bin"
  cp README.md "$dir/"
  export LOG="$dir/log"
  : > "$LOG"
  local got=0
  (cd "$dir" && env PATH="$dir/bin:/usr/bin:/bin" "$@" bash "$START" 0.1.0) > "$dir/out" 2>&1 || got=$?
  if [[ "$got" != "$want" ]]; then
    echo "FAIL $name: exit $got, wanted $want"; sed 's/^/    /' "$dir/out"; failures=$((failures + 1)); return 1
  fi
  echo "ok   $name (exit $got)"
}

expect_in() {  # expect_in CASE FILE TEXT
  if grep -qF -- "$3" "$work/$1/$2"; then echo "ok   $1: $2 has '$3'"; else
    echo "FAIL $1: $2 lacks '$3'"; failures=$((failures + 1)); fi
}
expect_not_in() {
  if grep -qF -- "$3" "$work/$1/$2"; then echo "FAIL $1: $2 has '$3'"; failures=$((failures + 1)); else
    echo "ok   $1: $2 has no '$3'"; fi
}

one="[{\"critical\":{\"image\":{\"docker-manifest-digest\":\"$D1\"}}}]"
two="[{\"critical\":{\"image\":{\"docker-manifest-digest\":\"$D1\"}}},{\"critical\":{\"image\":{\"docker-manifest-digest\": \"$D2\"}}}]"

# ── Cases ───────────────────────────────────────────────────────────────────
run_case happy 0 VERIFY_OUT="$one" || true
expect_in happy log "--certificate-identity https://github.com/Secure-Pride/secure-pride/.github/workflows/pride-locks-release.yml@refs/tags/pride-locks-v0.1.0"
expect_in happy log "--certificate-oidc-issuer https://token.actions.githubusercontent.com"
expect_in happy log "docker pull --quiet ghcr.io/secure-pride/pride-locks@$D1"
expect_in happy log "compose run --rm lock check-box PRIDE_LOCKS_IMAGE=ghcr.io/secure-pride/pride-locks@$D1"
expect_in happy out "export PRIDE_LOCKS_IMAGE=ghcr.io/secure-pride/pride-locks@$D1"
expect_not_in happy log "build"

run_case signature-fails 1 VERIFY_FAIL=1 VERIFY_OUT=x || true
expect_in signature-fails out "the signature check failed"
expect_not_in signature-fails log "docker pull"

run_case two-digests 1 VERIFY_OUT="$two" || true
expect_in two-digests out "didn't name exactly one image (found 2)"
expect_not_in two-digests log "docker pull"

run_case no-digest 1 VERIFY_OUT="[]" || true
expect_not_in no-digest log "docker pull"

run_case docker-down 1 DOCKER_DOWN=1 VERIFY_OUT="$one" || true
expect_in docker-down out "isn't running"
expect_not_in docker-down log "cosign"

run_case checkbox-fails 1 CHECKBOX_FAIL=1 VERIFY_OUT="$one" || true
expect_in checkbox-fails out "lock checks failed"
expect_not_in checkbox-fails out "export PRIDE_LOCKS_IMAGE"

# A version argument that isn't X.Y.Z must stop before any tool runs.
dir="$work/bad-arg"; mkdir -p "$dir"; make_stubs "$dir/bin"; cp README.md "$dir/"; export LOG="$dir/log"; : > "$LOG"
if (cd "$dir" && PATH="$dir/bin:/usr/bin:/bin" bash "$START" '1.0;rm' > "$dir/out" 2>&1); then
  echo "FAIL bad-arg: accepted '1.0;rm'"; failures=$((failures + 1))
else
  expect_in bad-arg out "isn't a version"
  [[ -s "$LOG" ]] && { echo "FAIL bad-arg: ran a tool"; failures=$((failures + 1)); } || echo "ok   bad-arg: ran no tool"
fi

# Without cosign on PATH, it stops and says how to install it.
if ! command -v cosign >/dev/null 2>&1 || [[ "$(command -v cosign)" != /usr/bin/* && "$(command -v cosign)" != /bin/* ]]; then
  dir="$work/no-cosign"; mkdir -p "$dir"; make_stubs "$dir/bin"; rm "$dir/bin/cosign"; cp README.md "$dir/"; export LOG="$dir/log"; : > "$LOG"
  if (cd "$dir" && PATH="$dir/bin:/usr/bin:/bin" bash "$START" 0.1.0 > "$dir/out" 2>&1); then
    echo "FAIL no-cosign: went ahead without cosign"; failures=$((failures + 1))
  else
    expect_in no-cosign out "cosign isn't installed"
    expect_not_in no-cosign log "docker pull"
  fi
fi

echo
if [[ "$failures" -gt 0 ]]; then echo "$failures check(s) failed"; exit 1; fi
echo "all start.sh checks passed"
