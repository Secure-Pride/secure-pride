#!/usr/bin/env bash
# Keep or revoke a script with a signed sign-off. Run it on your own machine,
# not in the box: it uses your SSH key, which the box never sees.
#
#   tools/sign-off.sh keep NAME KEY
#       NAME passed review-new (reviews/NAME.sign-off.json exists). Copies
#       drafts/scripts/NAME to kept/NAME and signs the review statement.
#   tools/sign-off.sh revoke SIGN_OFF_FILE KEY
#       Signs a revoke for the files a keep covered. The keep stays on record;
#       the revoke wins. SIGN_OFF_FILE is a *-keep.json file in sign-offs/.
#
# KEY is your private SSH key, for example ~/.ssh/id_ed25519. Its public half
# (KEY.pub) must be listed in sign-offs/allowed_signers; if it isn't, this
# prints the line to add and stops. Never overwrites a file.
#
# Folders can be moved with PRIDE_LOCKS_DRAFTS, PRIDE_LOCKS_REVIEWS,
# PRIDE_LOCKS_KEPT and PRIDE_LOCKS_SIGN_OFFS. Start each with ./ or /, because
# Docker Compose reads a bare name like kept as a named volume, not a folder.
set -euo pipefail

NAMESPACE="pride-locks"
NAME_PATTERN='^[a-z0-9][a-z0-9-]{0,62}$'

usage() { sed -n '4,10p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
fail() { echo "sign-off: $*" >&2; exit 1; }
absolute() { (cd "$(dirname "$1")" && printf '%s/%s\n' "$(pwd)" "$(basename "$1")"); }

[ "$#" -eq 3 ] || usage
action="$1"
case "$action" in keep|revoke) ;; *) usage ;; esac
command -v ssh-keygen >/dev/null || fail "ssh-keygen is not installed (it comes with OpenSSH)"
[ -f "$3" ] || fail "no key file at $3"
key="$(absolute "$3")"
[ -f "$key.pub" ] || fail "no public key at $key.pub"
target="$2"
if [ "$action" = revoke ]; then
  [ -f "$target" ] || fail "no sign-off file at $target"
  target="$(absolute "$target")"
fi

cd "$(dirname "$0")/.." || exit 1
drafts="${PRIDE_LOCKS_DRAFTS:-drafts}"
reviews="${PRIDE_LOCKS_REVIEWS:-reviews}"
kept="${PRIDE_LOCKS_KEPT:-kept}"
sign_offs="${PRIDE_LOCKS_SIGN_OFFS:-sign-offs}"
allowed="$sign_offs/allowed_signers"
mkdir -p "$kept" "$sign_offs"

# ── Is this key one the lock trusts? ────────────────────────────────────────
public_key="$(cut -d' ' -f2 "$key.pub")"
if [ ! -f "$allowed" ] || ! grep -qF -- "$public_key" "$allowed"; then
  echo "Your key isn't in $allowed yet. Check it's the right key, then add this line" >&2
  echo "(replace you@example.org with your name or email):" >&2
  echo "" >&2
  printf 'you@example.org namespaces="%s" %s\n' "$NAMESPACE" "$(cut -d' ' -f1,2 "$key.pub")" >&2
  exit 1
fi

stamp="$(date -u +%Y%m%dT%H%M%SZ)"

# ── Build the statement to sign ─────────────────────────────────────────────
if [ "$action" = keep ]; then
  name="$target"
  [[ "$name" =~ $NAME_PATTERN ]] || fail "'$name' is not a valid script name"
  statement="$reviews/$name.sign-off.json"
  [ -f "$statement" ] || fail "$statement not found. Run review-new $name first; it writes this file when every check passes."
  [ -d "$drafts/scripts/$name" ] || fail "$drafts/scripts/$name not found"
  if [ -e "$kept/$name" ]; then
    diff -rq "$drafts/scripts/$name" "$kept/$name" >/dev/null \
      || fail "$kept/$name already exists and differs from the draft. Move one of them aside first."
  else
    cp -R "$drafts/scripts/$name" "$kept/$name"
  fi
  out="$sign_offs/$stamp-$name-keep.json"
  [ -e "$out" ] && fail "$out already exists"
  cp "$statement" "$out"
else
  grep -q '^  "decision": "keep",$' "$target" || fail "$target is not a keep statement"
  name="$(sed -n 's/^  "script": "\([a-z0-9-]*\)",$/\1/p' "$target")"
  [[ "$name" =~ $NAME_PATTERN ]] || fail "can't read the script name from $target"
  out="$sign_offs/$stamp-$name-revoke.json"
  [ -e "$out" ] && fail "$out already exists"
  sed 's/^  "decision": "keep",$/  "decision": "revoke",/' "$target" > "$out"
  grep -q '^  "decision": "revoke",$' "$out" || fail "could not write the revoke statement"
fi

# ── Sign it ─────────────────────────────────────────────────────────────────
echo "Signing a $action for $name:"
grep -E '^  "(script|version|tree_sha256|reviewed)"' "$out" | sed 's/^ */  /'
if ! ssh-keygen -Y sign -f "$key" -n "$NAMESPACE" "$out" >/dev/null; then
  mv "$out" "$out.unsigned"
  fail "signing failed; the statement was kept as $out.unsigned for your records"
fi
echo "Signed: $out and $out.sig"
if [ "$action" = keep ]; then
  echo "Run it with: docker compose run --rm lock run $name"
else
  echo "$name will no longer run (unless a different version is kept later)."
fi
