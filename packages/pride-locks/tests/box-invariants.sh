#!/usr/bin/env bash
# Proves the lock holds, using the real container.
#   1. Started with compose.yaml, every box check passes.
#   2. Started WITHOUT the lock settings, run and review refuse to start.
#   3. The phish-check script passes review inside the lock.
#   4. A script the agent would leave in drafts/scripts passes review-new in
#      the review box, which can't see the inbox.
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

echo "All box invariants hold."
