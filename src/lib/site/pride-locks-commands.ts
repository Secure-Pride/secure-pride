/** Exact commands from packages/pride-locks/README.md. */
export const COMMANDS = {
  "linux": "export PRIDE_LOCKS_UID=$(id -u) PRIDE_LOCKS_GID=$(id -g)",
  "build": "docker compose build",
  "check": "docker compose run --rm lock check-box",
  "phish": "docker compose run --rm lock run phish-check",
  "agentBuild": "docker compose --profile agent build",
  "agentRun": "docker compose --profile agent run --rm agent",
  "review": "docker compose run --rm review review-new NAME",
  "sign": "tools/sign-off.sh keep NAME ~/.ssh/id_ed25519",
  "run": "docker compose run --rm lock run NAME",
  "list": "docker compose run --rm lock list",
  "agentDown": "docker compose --profile agent down"
} as const;
