# pride-locks

A locked box for one job. You put files in one folder. The job reads them with no internet and can't change anything else. Results land in another folder. Each job is a plain script that has passed a review you can read.

> **Version 0.1.0, slice 1 of the plan.** This slice is the box, the review step and one useful script. An AI agent inside the box comes in slice 2. See [What comes next](#what-comes-next).

## What you get today

| Part | What it does |
| --- | --- |
| The box | Runs one job with no network, no admin rights and read-only system files. It checks this itself and refuses to run if any check fails. |
| `phish-check` | Reads saved emails and lists the warning signs of phishing in each one, in plain language. |
| The review step | Tests a script, checks it has no network code and no passwords or keys in it, runs it twice to prove it gives the same result, and writes a review sheet a person signs off. |

## Before you start

You need **Docker** with **Docker Compose** on the computer that will run the box.

- Windows or Mac: install [Docker Desktop](https://docs.docker.com/desktop/).
- Linux: install [Docker Engine](https://docs.docker.com/engine/install/) and its Compose plugin.

You don't need a security engineer, an AI account or any internet access once the box is built.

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

## See the box hold

To check that the box refuses to run when it isn't locked, run the test script:

```bash
tests/box-invariants.sh
```

It starts the box once with its lock settings and three times without: twice with none, once as admin. Jobs must run only in the first case.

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

## What comes next

Each slice builds on the one before and ships on its own.

1. **Slice 1 (this one):** the box, the review step, `phish-check`.
2. **Slice 2:** an AI agent inside the box that writes scripts into the outbox. A small gatekeeper is its only way out. The gatekeeper allows one address, the AI provider's. It holds the API key, so the agent never sees it. It stops the job when the job goes over set limits, and writes down why. It reuses an existing breaker module (kintsugi, MIT licence).
3. **Slice 3:** stronger review. Each kept script gets a signed sign-off. Tiers set what a script may touch. Private details are removed from what goes to the AI provider. Design ideas come from the praxis-aegis policy gateway.
4. **Slice 4:** a published, signed image, so organizations don't have to build the box themselves.

## For maintainers

- Controller: `lock/run.py`. Standard library only.
- Scripts: `scripts/<name>/` with `manifest.json`, the script, its tests and sample inputs. In this version a script must be Python and declare `"network": false`.
- Tests: `python3 -I -m unittest discover -s tests -t tests` (controller) and `tests/box-invariants.sh` (needs Docker). CI runs both, plus a blocking image scan: `.github/workflows/pride-locks.yml`.
- The image is never pushed by CI. Publishing is slice 4 and needs a release decision.
- Why this lives here: [DECISION-018](../../docs/decisions/DECISION-018.md).
