#!/usr/bin/env bash
set -euo pipefail
# Use distinct passwords for this isolated test only.
export CI_DB_PASSWORD="$(openssl rand -hex 24)"
export CI_ROOT_PASSWORD="$(openssl rand -hex 24)"
compose=(docker compose -p hospital-ci -f ci/compose.test.yml)
cleanup() {
  rc=$?
  trap - EXIT
  if (( rc != 0 )); then "${compose[@]}" logs --tail 60 || true; fi
  # Deletes only the disposable hospital-ci volume; not the real DB.
  "${compose[@]}" down -v --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT
"${compose[@]}" down -v --remove-orphans
"${compose[@]}" config --quiet
"${compose[@]}" up -d --wait --wait-timeout 240
for (( attempt=1; attempt<=30; attempt++ )); do
  if curl -fsS --max-time 5 http://127.0.0.1:18080/api/health >/dev/null &&
     curl -fsS --max-time 5 http://127.0.0.1:18080/api/appointments >/dev/null; then
    curl -fsS --max-time 5 http://127.0.0.1:18080/ >/dev/null
    echo "CI smoke test passed: frontend, backend, and appointments table."
    exit 0
  fi
  sleep 3
done
echo "CI smoke test failed." >&2
exit 1
