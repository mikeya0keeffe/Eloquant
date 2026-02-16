#!/usr/bin/env bash
set -euo pipefail

docker compose run --rm \
  -e TEST_DATABASE_URL=postgresql+asyncpg://appuser:dbpassword@db:5432/store \
  web pytest "$@"
