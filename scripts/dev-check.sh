#!/usr/bin/env bash
set -euo pipefail

echo "=== DineOS Environment Check ==="
printf "node: "; node -v || echo "missing"
printf "npm: "; npm -v || echo "missing"
printf "python3: "; python3 --version || echo "missing"
printf "git: "; git --version || echo "missing"

if command -v psql >/dev/null 2>&1; then
  printf "psql: "; psql --version
elif [ -x /Applications/Postgres.app/Contents/Versions/latest/bin/psql ]; then
  printf "psql (Postgres.app): "; /Applications/Postgres.app/Contents/Versions/latest/bin/psql --version
else
  echo "psql: missing"
fi

if command -v redis-cli >/dev/null 2>&1; then
  printf "redis-cli: "; redis-cli --version
else
  echo "redis-cli: missing (optional in Phase 0; install with 'brew install redis')"
fi

echo "=== Check Complete ==="
