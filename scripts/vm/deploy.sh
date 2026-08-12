#!/usr/bin/env bash
# Deploy/update the stack on the VM. Runs ON the VM from the repo root:
#   bash scripts/vm/deploy.sh
set -euo pipefail

cd "$(dirname "$0")/../.."

if [ ! -f .env ]; then
  echo "no .env — copy .env.example and fill it first" >&2
  exit 1
fi

echo "== pull latest =="
git pull --ff-only || echo "git pull skipped (not a tracking branch?)"

echo "== render livekit configs from .env =="
set -a
# shellcheck disable=SC1091
source .env
set +a
mkdir -p infra/generated
for f in livekit sip egress; do
  envsubst < "infra/livekit/$f.yaml" > "infra/generated/$f.yaml"
done

echo "== compose up =="
PROFILES=""
if [ "${RECORDING_ENABLED:-false}" = "true" ]; then
  PROFILES="--profile recording"
fi
# Add --profile local-db if you are NOT using Supabase.
# shellcheck disable=SC2086
docker compose -f infra/docker-compose.prod.yml $PROFILES up -d --build

echo "== status =="
docker compose -f infra/docker-compose.prod.yml ps
echo "Done. First-time only: run migrations + seed against your DATABASE_URL:"
echo "  docker compose -f infra/docker-compose.prod.yml exec worker uv run python db/migrate.py"
echo "  docker compose -f infra/docker-compose.prod.yml exec worker uv run python db/seeds/seed.py"
