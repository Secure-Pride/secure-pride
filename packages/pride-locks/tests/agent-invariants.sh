#!/usr/bin/env bash
# Proves agent mode holds, against a stand-in model service. No real key and
# no real model are used.
#   1. Without a key, the gatekeeper refuses to start.
#   2. Started without the lock settings, the agent refuses to run.
#   3. With compose, the agent's box passes its own checks: no route out,
#      no model key inside, gatekeeper answering, Claude Code installed.
#      It can't see inbox/ or outbox/.
#   4. Inside the agent's box: the internet can't be reached and outside
#      names don't resolve. Claude Code starts (--version only).
#   5. The stand-in model gets the gatekeeper's key, never the agent's; a path
#      not on the list is refused; the kintsugi limit stops everything and the
#      break is journalled.
#   6. The agent's real command line runs, and its model call goes through
#      the gatekeeper. (The stand-in can't answer like a real model, so this
#      proves the wiring, not a finished job.)
# Uses its own folders under tests/.agent-test; never your task/ or drafts/.
# Run from packages/pride-locks after `docker compose --profile agent build`.
set -euo pipefail

cd "$(dirname "$0")/.." || exit 1
COMPOSE=(docker compose -f compose.yaml -f compose.test.yaml --profile agent)
GATEKEEPER_IMAGE="${PRIDE_LOCKS_GATEKEEPER_IMAGE:-pride-locks-gatekeeper:local}"
AGENT_IMAGE="${PRIDE_LOCKS_AGENT_IMAGE:-pride-locks-agent:local}"
TEST_KEY="pride-locks-test-key-0123456789abcdef"

fail() { echo "FAIL: $*" >&2; exit 1; }
cleanup() { "${COMPOSE[@]}" down --remove-orphans >/dev/null 2>&1 || true; }
trap cleanup EXIT

echo "== setup: throwaway CA, stand-in model, test policy and key"
rm -rf tests/.agent-test
mkdir -p tests/.agent-test/journal tests/.agent-test/task tests/.agent-test/drafts inbox
chmod 0777 tests/.agent-test/journal tests/.agent-test/drafts   # CI runner's uid differs from the boxes' uid
(
  cd tests/.agent-test
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 1 \
    -subj "/CN=pride-locks test CA" -keyout ca.key -out ca.pem \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null
  openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
    -subj "/CN=fake-model" -keyout server.key -out server.csr 2>/dev/null
  printf '%s\n' "basicConstraints=critical,CA:FALSE" "keyUsage=critical,digitalSignature" \
    "extendedKeyUsage=serverAuth" "subjectAltName=DNS:fake-model" \
    "subjectKeyIdentifier=hash" "authorityKeyIdentifier=keyid" > server.ext
  openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 1 \
    -extfile server.ext -out server.pem 2>/dev/null
  cp ../fake_model.py .
  printf '%s\n' "Write a script that counts the lines in each .txt file." > task/TASK.md
  printf '%s\n' "$TEST_KEY" > model_api_key
  cat > policy.toml <<'POLICY'
[upstream]
host = "fake-model"
port = 8443
key_header = "x-api-key"
allowed_paths = ["/v1/messages"]

[limits]
max_requests = 3
# Room for a real Claude Code request (step 6 sends about 7 KB); step 5 only
# needs the request count limit.
max_request_bytes = 1000000
max_total_request_bytes = 10000000
upstream_timeout_seconds = 10

[redaction]
groups = ["credentials", "card-numbers"]
POLICY
  find . -maxdepth 1 -type f -exec chmod 0644 {} +
)

echo "== 1. without a key, the gatekeeper refuses to start"
if output=$(docker run --rm --read-only "$GATEKEEPER_IMAGE" 2>&1); then
  fail "gatekeeper started without a key"
fi
grep -q "no model key" <<<"$output" || fail "unexpected gatekeeper message: $output"

echo "== 2. an unlocked agent container refuses to run"
if docker run --rm -v "$PWD/tests/.agent-test/task:/task:ro" -v "$PWD/tests/.agent-test/drafts:/outbox" "$AGENT_IMAGE" agent; then
  fail "unlocked agent container ran"
fi

echo "== 3. the agent's box passes its own checks"
"${COMPOSE[@]}" run --rm agent check-agent-box

touch inbox/private-sample.eml
if "${COMPOSE[@]}" run --rm --entrypoint ls agent /inbox /outbox | grep -q private-sample; then
  fail "the agent's box can see the inbox"
fi
rm -f inbox/private-sample.eml

echo "== 4. no way out but the gatekeeper; Claude Code starts in the box"
"${COMPOSE[@]}" run --rm --entrypoint python agent -I -c '
import socket, sys
try:
    socket.create_connection(("1.1.1.1", 443), timeout=5).close()
    sys.exit("FAIL: reached the internet")
except OSError:
    print("ok: internet unreachable")
try:
    socket.getaddrinfo("example.com", 443)
    sys.exit("FAIL: an outside name resolved")
except OSError:
    print("ok: outside names do not resolve")
'
"${COMPOSE[@]}" run --rm -e HOME=/work -e DISABLE_AUTOUPDATER=1 -e CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
  --entrypoint /opt/pride-locks/bin/claude agent --version

echo "== 5. key swap, redaction, refused path, kintsugi limit"
"${COMPOSE[@]}" run --rm --entrypoint python agent -I -c '
import json, sys, urllib.error, urllib.request
TEST_KEY = sys.argv[1]
FAKE_SECRET = "AKIA" + "PRIDELOCKSTEST01"
def post(path, data=b"{\"probe\": 1}"):
    request = urllib.request.Request("http://gatekeeper:8080" + path, data=data, method="POST",
        headers={"Content-Type": "application/json", "x-api-key": "agent-fake", "Authorization": "Bearer agent-fake"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)
status, echo = post("/v1/messages", json.dumps({"probe": "key " + FAKE_SECRET}).encode())
assert status == 200, (status, echo)
assert FAKE_SECRET not in echo["body"] and "[redacted:credentials]" in echo["body"], echo["body"]
print("ok: a key in the request was taken out before it left")
assert echo["headers"]["x-api-key"] == TEST_KEY, "model did not get the gatekeeper key"
assert "authorization" not in echo["headers"], "agent credentials leaked upstream"
print("ok: the model got the gatekeeper key, not the agent one")
status, _ = post("/v1/files")
assert status == 403, status
print("ok: a path not on the list was refused")
assert post("/v1/messages")[0] == 200 and post("/v1/messages")[0] == 200
status, reply = post("/v1/messages")
assert status == 503 and "max_requests" in reply["gatekeeper"], (status, reply)
assert post("/v1/messages")[0] == 503
print("ok: the limit stopped everything")
' "$TEST_KEY"
grep -q '"fatal": true' tests/.agent-test/journal/breaks.jsonl || fail "the trip was not journalled"
grep -q '"kind": "refused_path"' tests/.agent-test/journal/breaks.jsonl || fail "the refused path was not journalled"
[ "$(wc -l < tests/.agent-test/journal/requests.jsonl)" -eq 3 ] || fail "requests.jsonl should list 3 forwarded requests"
if grep -q "$TEST_KEY" tests/.agent-test/journal/*.jsonl; then fail "the key was written to the journal"; fi
grep -q '"kind": "redacted"' tests/.agent-test/journal/breaks.jsonl || fail "the redaction was not journalled"
if grep -q "PRIDELOCKSTEST01" tests/.agent-test/journal/*.jsonl; then fail "a redacted value was written to the journal"; fi

echo "== 6. the agent's real command line reaches the model only through the gatekeeper"
"${COMPOSE[@]}" down --remove-orphans >/dev/null 2>&1   # a fresh gatekeeper: step 5 tripped it
forwarded_before=$(wc -l < tests/.agent-test/journal/requests.jsonl)
set +e
timeout 300 "${COMPOSE[@]}" run --rm agent agent --max-turns 1 > tests/.agent-test/agent-run.log 2>&1
code=$?
set -e
tail -n 15 tests/.agent-test/agent-run.log
echo "-- gatekeeper journal (requests, then breaks):"
tail -n 5 tests/.agent-test/journal/requests.jsonl tests/.agent-test/journal/breaks.jsonl
forwarded_after=$(wc -l < tests/.agent-test/journal/requests.jsonl)
[ "$forwarded_after" -gt "$forwarded_before" ] || fail "the agent's model call never reached the gatekeeper (exit $code)"
if grep -q "$TEST_KEY" tests/.agent-test/agent-run.log; then fail "the key reached the agent's output"; fi
echo "ok: the agent ran (exit $code) and its model call went through the gatekeeper"

echo "All agent invariants hold."
