# pride-locks

A locked box for one job. You put files in one folder. The job reads them with no internet and can't change anything else. Results land in another folder. Each job is a plain script that has passed a review you can read.

> **Version 0.1.0, slice 4 of the plan.** Slice 1 is the box, the review step and one useful script. Slice 2 adds an AI agent that writes new scripts inside its own box. Slice 3 makes a person's signed sign-off the only way a new script can run. Slice 3b takes keys and card numbers out of what the agent sends to the AI provider. Slice 4 publishes a signed, ready-made box you can download instead of building. See [What comes next](#what-comes-next).

## What you get today

| Part | What it does |
| --- | --- |
| The box | Runs one job with no network, no admin rights and read-only system files. It checks this itself and refuses to run if any check fails. |
| `phish-check` | Reads saved emails and lists the warning signs of phishing in each one, in plain language. |
| The review step | Tests a script, checks it has no network code and no passwords or keys in it, runs it twice to prove it gives the same result, and writes a review sheet a person signs off. |
| Agent mode (optional) | An AI agent (Claude Code) writes a new script for a job you describe. It works in its own locked box. Its only way out is a gatekeeper that holds your AI key and stops the job at set limits. See [Use the agent](#use-the-agent-optional). |

## Before you start

You need **Docker** with **Docker Compose** on the computer that will run the box.

- Windows or Mac: install [Docker Desktop](https://docs.docker.com/desktop/).
- Linux: install [Docker Engine](https://docs.docker.com/engine/install/) and its Compose plugin.

You don't need a security engineer, an AI account or any internet access once the box is built. Agent mode is the one exception: it needs an Anthropic API key and internet access for the gatekeeper.

## Set it up

1. **Get this folder.** Download the Secure Pride repository and open a terminal in `packages/pride-locks`.
2. **Linux only: make the results yours.** Run this once in the same terminal:

   ```bash
   export PRIDE_LOCKS_UID=$(id -u) PRIDE_LOCKS_GID=$(id -g)
   ```

   Windows and Mac skip this step.
3. **Build the box.**

   ```bash
   docker compose build
   ```

4. **Check the box is locked.**

   ```bash
   docker compose run --rm lock check-box
   ```

   Every line should say `PASS`. If one says `FAIL`, stop and see [If something goes wrong](#if-something-goes-wrong).

### Or download the ready-made box

You can skip step 3 and download the box Secure Pride built and signed. Agent mode still needs step 3, because the agent box is never published.

**The quick way, on Mac or Linux.** Install [cosign](https://docs.sigstore.dev/cosign/system_config/installation/), then run this one command in `packages/pride-locks`:

```bash
tools/start.sh
```

It checks your tools, checks the signature, downloads the box by the fingerprint it checked, and runs the lock checks. It never skips the signature check. At the end it prints one `export` line to paste, so the commands below use the box you checked. If a step fails, it stops and says what to do.

**Step by step, or on Windows:**


1. **Check the signature.** Install [cosign](https://docs.sigstore.dev/cosign/system_config/installation/), then run:

   ```bash
   cosign verify ghcr.io/secure-pride/pride-locks:0.1.0 \
     --certificate-identity https://github.com/Secure-Pride/secure-pride/.github/workflows/pride-locks-release.yml@refs/tags/pride-locks-v0.1.0 \
     --certificate-oidc-issuer https://token.actions.githubusercontent.com
   ```

   It should print `Verification for ghcr.io/secure-pride/pride-locks:0.1.0` and list the checks that passed. If it prints an error, don't use the image.
2. **Download it and tell compose to use it.**

   ```bash
   docker pull ghcr.io/secure-pride/pride-locks:0.1.0
   export PRIDE_LOCKS_IMAGE=ghcr.io/secure-pride/pride-locks:0.1.0
   ```

   On Windows PowerShell, use `$env:PRIDE_LOCKS_IMAGE = "ghcr.io/secure-pride/pride-locks:0.1.0"` for the second line.
3. **Check the box is locked**, as in step 4 above. Run every command below in the same terminal, so compose keeps using the downloaded box.

**Don't build in this terminal.** While `PRIDE_LOCKS_IMAGE` is set, `docker compose build` and `docker compose --profile agent build` build the box from your copy of the folder and save it under the published name. Your computer then holds your own build, not the signed one, and nothing tells you. To build, for example for agent mode, open a new terminal, or clear the setting first:

```bash
unset PRIDE_LOCKS_IMAGE
```

On Windows PowerShell, use `Remove-Item Env:PRIDE_LOCKS_IMAGE`. If you built by mistake, run the `docker pull` line in step 2 again. It replaces your build with the signed box.

## Check emails for phishing

1. **Save the emails.** In your mail app, save or export each suspicious message as a `.eml` file.
2. **Put them in the `inbox` folder** inside `packages/pride-locks`.
3. **Run the check.**

   ```bash
   docker compose run --rm lock run phish-check
   ```

4. **Read the report** at `outbox/phish-check/report.md`. Each message gets one of three results: *likely phishing*, *suspicious* or *no warning signs found*.

The report lists warning signs. It can't prove a message is safe. Don't open links or attachments in a flagged message. Contact the person it claims to be from, using details you already have.

## Review a script before you trust it

```bash
docker compose run --rm lock review phish-check
```

This writes `outbox/review/phish-check.md`. The sheet says what the script claims to do and shows each automatic check as PASS or FAIL. It ends with a short checklist for a person. It also lists a fingerprint (SHA-256) for every file, so you can tell later if a copy was changed.

A script you keep should pass every automatic check **and** have a person tick the checklist.

## Keep a script with a signed sign-off

A script the agent wrote can only run in the box once a person signs for it. The signature covers the exact files you reviewed. If any file changes later, the script stops running until someone reviews and signs it again.

You need an SSH key. Many people already have one at `~/.ssh/id_ed25519`. If you don't, make one with `ssh-keygen -t ed25519`.

1. **Review it.** `docker compose run --rm review review-new NAME`. When every check passes, this also writes `reviews/NAME.sign-off.json`, the statement you sign.
2. **Read the script and tick the checklist** in `reviews/NAME.md`.
3. **Sign it, on your own computer:**

   ```bash
   tools/sign-off.sh keep NAME ~/.ssh/id_ed25519
   ```

   The first time, it stops and prints one line for `sign-offs/allowed_signers`. That file lists whose signatures the box accepts. Check the line, put your name or email at the start, add it to the file, and run the command again.
4. **Run it:** `docker compose run --rm lock run NAME`. Run `docker compose run --rm lock list` to see which kept scripts may run and why.

**Change your mind?** `tools/sign-off.sh revoke sign-offs/FILE-keep.json ~/.ssh/id_ed25519` signs a revoke. Nothing is deleted: the keep stays on record, and the revoke wins.

**Keep these safe.** `kept/` holds the scripts and `sign-offs/` holds the signed statements. Back both up. Only people you trust should be able to change `sign-offs/allowed_signers`, because it decides whose signatures count. Your private key never goes in either folder.

The scripts that come with pride-locks, such as `phish-check`, don't need a sign-off. They are reviewed in this project and built into the box.

## Use the agent (optional)

The agent writes a new script for you. It never runs your real files. You review its script and sign for it, then use it in the box.

**What it can see.** Only two folders: `task` (what you give it) and `drafts` (what it makes). It can't see `inbox`, `outbox` or anything else of yours.

**What leaves your computer.** Anything in `task`, and whatever the agent writes, can be sent to Anthropic, the AI provider. Put no real names, emails or private details in `task`. Use made-up examples.

1. **Give the gatekeeper your key.** Create a file called `model_api_key` in the `secrets` folder. Put your Anthropic API key in it, on one line, and nothing else. Never share or commit this file. On Linux, make it readable only by you:

   ```bash
   chmod 600 secrets/model_api_key
   ```

2. **Build the agent's boxes.** This downloads Claude Code and checks its fingerprint. If you set `PRIDE_LOCKS_IMAGE` to use the ready-made box, clear it first (see [Don't build in this terminal](#or-download-the-ready-made-box)).

   ```bash
   docker compose --profile agent build
   ```

3. **Describe the job.** Write what you need in `task/TASK.md`, in plain words. For example: "Write a script that lists every link in a saved web page."
4. **Run the agent.**

   ```bash
   docker compose --profile agent run --rm agent
   ```

   The agent puts its script in `drafts/scripts/NAME` and its notes in `drafts/answer.md`.
5. **Review the draft.** Use the name the agent gave you.

   ```bash
   docker compose run --rm review review-new NAME
   ```

   The review sheet lands in `reviews/NAME.md`. The review box can't see your `inbox`, and it can't change the draft. To use the script, [keep it with a signed sign-off](#keep-a-script-with-a-signed-sign-off).
6. **Stop the gatekeeper** when you're done.

   ```bash
   docker compose --profile agent down
   ```

**Limits.** The gatekeeper counts every call to the AI provider. If a job goes over a limit, it stops everything and writes down why in `journal/breaks.jsonl`. Every call it passed on is listed in `journal/requests.jsonl`, with its size but not its content. The limits are in `gatekeeper/policy.toml`. Read the journal before you raise one: the limit usually caught something real.

**Redaction.** Before a call leaves, the gatekeeper takes out API keys, tokens, private keys and card numbers. It puts a marker like `[redacted:credentials]` in their place, so the agent can still finish the job. The journal counts what was taken out but never keeps the values. You can also take out email addresses: add `"email-addresses"` to `groups` in the `[redaction]` part of `gatekeeper/policy.toml`. It's off by default because a phishing checker needs to see them.

Redaction only finds things that look like a key or a card. It can't spot private facts written in plain words, such as someone's health, gender or sexual orientation. Keep files like that out of the agent's task folder.

**Keep the agent image to yourself.** The agent image contains Claude Code, which isn't ours to share. Never push it to a public registry.

## See the box hold

To check that the box refuses to run when it isn't locked, run the test script:

```bash
tests/box-invariants.sh
```

It starts the box once with its lock settings and three times without: twice with none, once as admin. Jobs must run only in the first case. It also reviews a draft the way `review-new` does. Then it keeps a copy of `phish-check` with a throwaway key and shows it refused while unsigned, after a file changes and after a revoke.

For agent mode, `tests/agent-invariants.sh` does the same with a stand-in AI service and a test key. It checks four things. The agent's box has no way out but the gatekeeper. The AI service gets the gatekeeper's key, never the agent's. A test key in a call arrives as a marker and never reaches the journal. A limit stops everything.

## What the lock settings do

Every setting is in `compose.yaml`, with a comment on each line.

| Setting | Why |
| --- | --- |
| `network_mode: none` | The job can't send your files anywhere. |
| `read_only: true` | The job can't change the system it runs on. |
| `cap_drop: [ALL]` and `no-new-privileges` | The job has no admin powers and can't gain any. |
| Not running as user 0 | The job never runs as admin. |
| `inbox` read-only | The job can't change or delete what you gave it. |
| `outbox` writable | The only place results survive after the job ends. |
| `/work` in memory | Scratch space, wiped when the job ends. |
| Limits on memory, CPU and processes | A runaway job can't take over the computer. |

## If something goes wrong

- **`FAIL: no network`** or **`FAIL: system files read-only`**: start the box with `docker compose run`, not `docker run`. The compose file carries the lock settings.
- **`FAIL: not root`**: the box was started as admin. On Linux, repeat step 2 of the setup as your normal user, not as root.
- **`Permission denied` writing to `outbox`**: on Linux, repeat step 2 of the setup, then run the job again.
- **`no script called ...`**: run `docker compose run --rm lock list` to see the scripts in this box.
- **`dependency failed to start`** in agent mode: the gatekeeper didn't start. Run `docker compose --profile agent logs gatekeeper`. It names the problem, for example a missing key file.
- **`The gatekeeper didn't send this request`** (a 400 error): the call couldn't be checked for secrets, so it wasn't sent. Read `journal/breaks.jsonl` for the reason.
- **The agent stops with a 503 error**: a limit was reached. Read `journal/breaks.jsonl`, then run `docker compose --profile agent down` to reset the gatekeeper.
- **`won't run: not signed`**, **`changed`** or **`revoked`**: the kept script has no valid sign-off for its current files. Review it again and sign it (see [Keep a script](#keep-a-script-with-a-signed-sign-off)).
- **`signature doesn't check out against allowed_signers`**: the key that signed isn't listed in `sign-offs/allowed_signers`, or the statement was changed after signing.
- **`kept scripts need the box's own user`**: you set `PRIDE_LOCKS_UID` to your own user id. Kept scripts must run as the box's user for now. Leave `PRIDE_LOCKS_UID` and `PRIDE_LOCKS_GID` unset for that run.

## What comes next

Each slice builds on the one before and ships on its own.

1. **Slice 1 (done):** the box, the review step, `phish-check`.
2. **Slice 2 (done):** an AI agent inside its own box that writes draft scripts. A small gatekeeper is its only way out. The gatekeeper allows one address, the AI provider's. It holds the API key, so the agent never sees it. It stops the job when the job goes over set limits, and writes down why. It reuses an existing breaker module (kintsugi, MIT licence).
3. **Slice 3 (done):** a signed sign-off. A script the agent wrote runs only after a person signs for its exact files with their SSH key, and a signed revoke stops it again.
4. **Slice 3b (done):** keys, tokens and card numbers are taken out of what goes to the AI provider. Tiers for what a script may touch come once scripts can touch more than their own folders. Design ideas come from the praxis-aegis policy gateway.
5. **Slice 4 (this one):** a published, signed box image, so organizations don't have to build the box themselves. See [Or download the ready-made box](#or-download-the-ready-made-box).

## How pride-locks is built

Every change aims for three things, in the founder's words: "zero friction adoption, security as a first class, and accessibility as design".

- **Easy to adopt.** A small organization with no security engineer can set it up from this page alone. A step that needs expert help is a bug to fix.
- **Security first.** A change that weakens a lock, the review or the sign-off doesn't ship, however convenient it would be. Every change runs the tests and the box checks in CI, and every release is scanned and signed.
- **Accessible by design.** Plain words, one step at a time, commands you can copy, and output a screen reader can read. Web pages meet WCAG 2.1 AA.

Each change gets a line in [CHANGELOG.md](CHANGELOG.md), and each release a version number that says how big the change is. The changelog explains the numbers.

## For maintainers

- Controller: `lock/run.py`, with sign-off checks in `lock/signoff.py`. Standard library only; signatures are checked by OpenSSH's `ssh-keygen -Y verify` (namespace `pride-locks`).
- Sign-off helper: `tools/sign-off.sh`, run on the reviewer's machine. Never overwrites a file.
- Gatekeeper: `gatekeeper/gatekeeper.py`, `gatekeeper/redact.py` and `gatekeeper/kintsugi.py` (adapted from mazze93/ollama-vault-rag, MIT; notice in `gatekeeper/LICENSE-kintsugi`). Standard library only.
- Agent: Claude Code, pinned by version and sha512 in `agent/claude-pin.json` and fetched at build time by `agent/fetch_claude.py`. Its rules are in `agent/instructions.md`. Bump the pin by hand.
- Scripts: `scripts/<name>/` with `manifest.json`, the script, its tests and sample inputs. In this version a script must be Python and declare `"network": false`.
- Tests: `python3 -I -m unittest discover -s tests -t tests` (controller, sign-offs, gatekeeper, redaction, kintsugi; the OpenSSH tests are skipped where `ssh-keygen` is missing), `tests/box-invariants.sh` and `tests/agent-invariants.sh` (need Docker). CI runs all three, plus blocking image scans of the box and the gatekeeper: `.github/workflows/pride-locks.yml`.
- Quick start: `tools/start.sh` (Bash 3.2 or newer, so it runs on a stock Mac). `tests/start-test.sh` tests it with stand-in `docker` and `cosign`, so CI needs no published image.
- Versions: [semantic versioning](https://semver.org/spec/v2.0.0.html), explained at the top of `CHANGELOG.md`. Add a line under **Unreleased** in every pull request that changes what a user sees. `tools/version-check.sh` checks that the README's version has a changelog section; CI runs it on every pull request and the release runs it against the tag.
- CI never pushes an image. Releases come from `.github/workflows/pride-locks-release.yml`, run by a tag `pride-locks-vX.Y.Z` on `main`. It reruns the tests and the box checks, scans the image, then pushes the box image to `ghcr.io/secure-pride/pride-locks` and signs it. To release, raise the version in the banner at the top of this README and move the **Unreleased** lines in `CHANGELOG.md` under that version, in one pull request. Then push a signed tag on the merged commit; the release refuses a tag that doesn't match. The agent image is never published.
- Why: [DECISION-018](../../docs/decisions/DECISION-018.md) (the slices), [DECISION-019](../../docs/decisions/DECISION-019.md) (the agent and the gatekeeper), [DECISION-020](../../docs/decisions/DECISION-020.md) (signed sign-offs), [DECISION-021](../../docs/decisions/DECISION-021.md) (redaction) and [DECISION-023](../../docs/decisions/DECISION-023.md) (the published image).
