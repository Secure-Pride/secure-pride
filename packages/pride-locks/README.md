# pride-locks

A locked box for one job. You put files in one folder. The job reads them with no internet and can't change anything else. Results land in another folder. Each job is a plain script that has passed a review you can read.

> **Version 0.1.0, slice 2 of the plan.** Slice 1 is the box, the review step and one useful script. Slice 2 adds an AI agent that writes new scripts inside its own box. See [What comes next](#what-comes-next).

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

## Use the agent (optional)

The agent writes a new script for you. It never runs your real files. You review its script, then use it in the box like any other.

**What it can see.** Only two folders: `task` (what you give it) and `drafts` (what it makes). It can't see `inbox`, `outbox` or anything else of yours.

**What leaves your computer.** Anything in `task`, and whatever the agent writes, can be sent to Anthropic, the AI provider. Put no real names, emails or private details in `task`. Use made-up examples.

1. **Give the gatekeeper your key.** Create a file called `model_api_key` in the `secrets` folder. Put your Anthropic API key in it, on one line, and nothing else. Never share or commit this file. On Linux, make it readable only by you:

   ```bash
   chmod 600 secrets/model_api_key
   ```

2. **Build the agent's boxes.** This downloads Claude Code and checks its fingerprint.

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

   The review sheet lands in `reviews/NAME.md`. The review box can't see your `inbox`, and it can't change the draft.
6. **Stop the gatekeeper** when you're done.

   ```bash
   docker compose --profile agent down
   ```

**Limits.** The gatekeeper counts every call to the AI provider. If a job goes over a limit, it stops everything and writes down why in `journal/breaks.jsonl`. Every call it passed on is listed in `journal/requests.jsonl`, with its size but not its content. The limits are in `gatekeeper/policy.toml`. Read the journal before you raise one: the limit usually caught something real.

**Keep the agent image to yourself.** The agent image contains Claude Code, which isn't ours to share. Never push it to a public registry.

## See the box hold

To check that the box refuses to run when it isn't locked, run the test script:

```bash
tests/box-invariants.sh
```

It starts the box once with its lock settings and three times without: twice with none, once as admin. Jobs must run only in the first case. It also reviews a draft the way `review-new` does.

For agent mode, `tests/agent-invariants.sh` does the same with a stand-in AI service and a test key. It checks three things. The agent's box has no way out but the gatekeeper. The AI service gets the gatekeeper's key, never the agent's. A limit stops everything.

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
- **The agent stops with a 503 error**: a limit was reached. Read `journal/breaks.jsonl`, then run `docker compose --profile agent down` to reset the gatekeeper.

## What comes next

Each slice builds on the one before and ships on its own.

1. **Slice 1 (done):** the box, the review step, `phish-check`.
2. **Slice 2 (this one):** an AI agent inside its own box that writes draft scripts. A small gatekeeper is its only way out. The gatekeeper allows one address, the AI provider's. It holds the API key, so the agent never sees it. It stops the job when the job goes over set limits, and writes down why. It reuses an existing breaker module (kintsugi, MIT licence).
3. **Slice 3:** stronger review. Each kept script gets a signed sign-off. Tiers set what a script may touch. Private details are removed from what goes to the AI provider. Design ideas come from the praxis-aegis policy gateway.
4. **Slice 4:** a published, signed image, so organizations don't have to build the box themselves.

## For maintainers

- Controller: `lock/run.py`. Standard library only.
- Gatekeeper: `gatekeeper/gatekeeper.py` and `gatekeeper/kintsugi.py` (adapted from mazze93/ollama-vault-rag, MIT; notice in `gatekeeper/LICENSE-kintsugi`). Standard library only.
- Agent: Claude Code, pinned by version and sha512 in `agent/claude-pin.json` and fetched at build time by `agent/fetch_claude.py`. Its rules are in `agent/instructions.md`. Bump the pin by hand.
- Scripts: `scripts/<name>/` with `manifest.json`, the script, its tests and sample inputs. In this version a script must be Python and declare `"network": false`.
- Tests: `python3 -I -m unittest discover -s tests -t tests` (controller, gatekeeper, kintsugi), `tests/box-invariants.sh` and `tests/agent-invariants.sh` (need Docker). CI runs all three, plus blocking image scans of the box and the gatekeeper: `.github/workflows/pride-locks.yml`.
- No image is pushed by CI. Publishing the box is slice 4 and needs a release decision. The agent image is never published.
- Why: [DECISION-018](../../docs/decisions/DECISION-018.md) (the slices) and [DECISION-019](../../docs/decisions/DECISION-019.md) (the agent and the gatekeeper).
