#!/usr/bin/env bash
# Proves the lock holds, using the real container.
#   1. Started with compose.yaml, every box check passes.
#   2. Started WITHOUT the lock settings, run and review refuse to start.
#   3. The phish-check script passes review inside the lock.
#   4. A script the agent would leave in drafts/scripts passes review-new in
#      the review box, which can't see the inbox.
#   5. A kept script runs only with a signed sign-off for its exact files:
#      unsigned, changed or revoked, it refuses. Needs ssh-keygen on the host.
# Run from packages/pride-locks after `docker compose build`.
set -euo pipefail

IMAGE="${PRIDE_LOCKS_IMAGE:-pride-locks:local}"
cd "$(dirname "$0")/.." || exit 1
mkdir -p inbox outbox reviews drafts/scripts
chmod 0777 outbox reviews   # CI runner's uid differs from the lock's uid 10001

fail() { echo "FAIL: $*" >&2; exit 1; }

echo "== 1. locked box passes its own checks"
docker compose run --rm lock check-box

echo "== 2. an unlocked container refuses to run a job"
for command in "run phish-check" "review phish-check"; do
  # shellcheck disable=SC2086 # word-splitting the command is intended
  if docker run --rm -v "$PWD/inbox:/inbox:ro" -v "$PWD/outbox:/outbox" "$IMAGE" $command; then
    fail "unlocked container ran: $command"
  fi
done
if docker run --rm --user 0:0 --network none --read-only --cap-drop ALL \
     --security-opt no-new-privileges:true --tmpfs /work:mode=1777 \
     -v "$PWD/inbox:/inbox:ro" -v "$PWD/outbox:/outbox" "$IMAGE" run phish-check; then
  fail "container running as root ran a job"
fi

echo "== 3. phish-check passes review inside the lock"
docker compose run --rm lock review phish-check
grep -q "PASSED the automatic checks" outbox/review/phish-check.md || fail "review sheet missing or failed"

echo "== 4. review-new reviews a candidate from drafts/scripts, without the inbox"
if [ -e drafts/scripts/phish-check ]; then
  # Never overwrite something that might be yours.
  diff -rq scripts/phish-check drafts/scripts/phish-check >/dev/null \
    || fail "drafts/scripts/phish-check exists and differs; move it aside first"
else
  cp -R scripts/phish-check drafts/scripts/phish-check
fi
touch inbox/private-sample.eml
docker compose run --rm review review-new phish-check
grep -q "PASSED the automatic checks" reviews/phish-check.md || fail "review-new sheet missing or failed"
if docker compose run --rm --entrypoint ls review /inbox | grep -q private-sample; then
  fail "the review box can see the inbox"
fi
rm -f inbox/private-sample.eml

echo "== 5. a kept script runs only with a signed sign-off"
command -v ssh-keygen >/dev/null || fail "ssh-keygen is needed on the host for this step"
T=./tests/.box-test                # test-owned scratch; never your kept/ or sign-offs/
rm -rf "$T"
mkdir -p "$T/drafts/scripts" "$T/reviews" "$T/kept" "$T/sign-offs"
chmod 0777 "$T/reviews"
export PRIDE_LOCKS_DRAFTS="$T/drafts" PRIDE_LOCKS_REVIEWS="$T/reviews" \
       PRIDE_LOCKS_KEPT="$T/kept" PRIDE_LOCKS_SIGN_OFFS="$T/sign-offs"
cp -R scripts/phish-check "$T/drafts/scripts/phish-copy"
sed -i.orig 's/"name": "phish-check"/"name": "phish-copy"/' "$T/drafts/scripts/phish-copy/manifest.json"
rm -f "$T/drafts/scripts/phish-copy/manifest.json.orig"
ssh-keygen -q -t ed25519 -N "" -C pride-locks-test -f "$T/key"

refuses() {  # $1: what the refusal should say
  if output=$(docker compose run --rm lock run phish-copy 2>&1); then fail "ran without a valid sign-off ($1)"; fi
  grep -q "$1" <<<"$output" || fail "unexpected refusal, wanted '$1': $output"
  echo "ok: refused ($1)"
}

docker compose run --rm review review-new phish-copy
[ -f "$T/reviews/phish-copy.sign-off.json" ] || fail "review-new wrote no sign-off statement"
cp -R "$T/drafts/scripts/phish-copy" "$T/kept/phish-copy"
refuses "not signed"
if tools/sign-off.sh keep phish-copy "$T/key" 2>/dev/null; then fail "signed with a key not in allowed_signers"; fi
printf 'tester@example.org namespaces="pride-locks" %s\n' "$(cut -d' ' -f1,2 "$T/key.pub")" > "$T/sign-offs/allowed_signers"
tools/sign-off.sh keep phish-copy "$T/key"
docker compose run --rm lock run phish-copy
docker compose run --rm lock list | grep -q "phish-copy: may run" || fail "list doesn't show phish-copy as kept"
echo "# changed after sign-off" >> "$T/kept/phish-copy/phish_check.py"
refuses "changed"
sed -i.orig '$d' "$T/kept/phish-copy/phish_check.py" && rm -f "$T/kept/phish-copy/phish_check.py.orig"
docker compose run --rm lock run phish-copy >/dev/null
tools/sign-off.sh revoke "$(ls "$T"/sign-offs/*-phish-copy-keep.json)" "$T/key"
refuses "revoked"
unset PRIDE_LOCKS_DRAFTS PRIDE_LOCKS_REVIEWS PRIDE_LOCKS_KEPT PRIDE_LOCKS_SIGN_OFFS

echo "All box invariants hold."
