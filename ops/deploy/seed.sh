#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=ops/deploy/lib.sh
source "$ROOT/ops/deploy/lib.sh"

require_command kubectl

POD="$(kube get pod -l app.kubernetes.io/name=postgres \
  -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)"
[ -n "$POD" ] || fail "the postgres pod is not running (is the cluster up?)"

shopt -s nullglob
seeds=("$ROOT"/database/postgres/seeds/*.sql)
shopt -u nullglob
[ "${#seeds[@]}" -gt 0 ] || fail "no seed files under database/postgres/seeds"

for file in "${seeds[@]}"; do
  log "seeding $(basename "$file")"
  kube exec -i "$POD" -- psql -U workpulse -d workpulse \
    -v ON_ERROR_STOP=1 <"$file" >/dev/null
done

log "seed complete"
