#!/usr/bin/env bash
#
# WorkPulse — Single-VPS 1-command production deploy (CloudFly 4 GB RAM + Swap).
#
# Ordering matches ops/deploy/deploy.sh:
#   generate/load .env -> build api & web -> infra (waited healthy) ->
#   minio-init -> alembic migrate (gate) -> demo seed -> Debezium CDC register ->
#   api + web + 5 workers + caddy -> HTTPS smoke check.
#
# Optional overrides:
#   APP_DOMAIN       (default: workpulse.103-82-20-221.sslip.io)
#   S3_DOMAIN        (default: s3.103-82-20-221.sslip.io)
#   VPS_SKIP_BUILD=1 (reuse existing local images)
#   VPS_SKIP_SEED=1  (skip demo SQL seeds)
#   VPS_SKIP_SMOKE=1 (skip post-deploy HTTPS smoke probe)

set -euo pipefail

VPS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$VPS_DIR/../../.." && pwd)"
COMPOSE_FILE="$VPS_DIR/docker-compose.prod.yml"
ENV_FILE="$VPS_DIR/.env"
PROJECT_NAME="workpulse-prod"

log() {
  printf '[workpulse-vps] %s\n' "$*"
}

fail() {
  printf '[workpulse-vps] ERROR: %s\n' "$*" >&2
  exit 1
}

for cmd in docker curl python3; do
  command -v "$cmd" >/dev/null 2>&1 || fail "missing required command: $cmd"
done

if ! docker compose version >/dev/null 2>&1; then
  fail "docker compose plugin is required (install docker-compose-plugin or docker-compose-v2)"
fi

# --- 1. Generate or load untracked credentials (mode 600) --------------------
if [[ ! -f "$ENV_FILE" ]]; then
  APP_DOMAIN_DEFAULT="${APP_DOMAIN:-workpulse.103-82-20-221.sslip.io}"
  S3_DOMAIN_DEFAULT="${S3_DOMAIN:-s3.103-82-20-221.sslip.io}"
  log "generating $ENV_FILE with random URL-safe credentials (APP_DOMAIN=$APP_DOMAIN_DEFAULT)"

  umask 077
  python3 - "$ENV_FILE" "$APP_DOMAIN_DEFAULT" "$S3_DOMAIN_DEFAULT" <<'PY'
import secrets
import sys
from pathlib import Path

env_path, app_domain, s3_domain = sys.argv[1], sys.argv[2], sys.argv[3]
content = "\n".join(
    [
        f"APP_DOMAIN={app_domain}",
        f"S3_DOMAIN={s3_domain}",
        f"POSTGRES_PASSWORD={secrets.token_hex(24)}",
        f"CLICKHOUSE_PASSWORD={secrets.token_hex(24)}",
        f"STORAGE_ACCESS_KEY=wp{secrets.token_hex(12)}",
        f"STORAGE_SECRET_KEY={secrets.token_hex(24)}",
        "STORAGE_BUCKET=documents",
        "RESEND_API_KEY=",
        "RESEND_FROM_ADDRESS=",
        "SLACK_BOT_TOKEN=",
        "SLACK_CHANNEL_ID=",
        "",
    ]
)
Path(env_path).write_text(content, encoding="utf-8")
PY
  chmod 600 "$ENV_FILE"
else
  log "reusing existing $ENV_FILE"
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

[[ -n "${APP_DOMAIN:-}" ]] || fail "APP_DOMAIN is empty in $ENV_FILE"
[[ -n "${S3_DOMAIN:-}" ]] || fail "S3_DOMAIN is empty in $ENV_FILE"
[[ -n "${POSTGRES_PASSWORD:-}" ]] || fail "POSTGRES_PASSWORD is empty in $ENV_FILE"

dc() {
  docker compose -p "$PROJECT_NAME" --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

# --- 2. Build images sequentially (keeps peak RAM safe on 4 GB VPS) ----------
if [[ "${VPS_SKIP_BUILD:-0}" != "1" ]]; then
  log "building workpulse-api:prod"
  dc build api
  log "building workpulse-web:prod (NEXT_PUBLIC_API_URL=https://$APP_DOMAIN)"
  dc build web
else
  log "VPS_SKIP_BUILD=1: skipping image builds"
fi

# --- 3. Start infrastructure and wait until healthy --------------------------
log "starting infrastructure (postgres, redis, kafka, clickhouse, minio, kafka-connect)"
dc up -d --wait postgres redis kafka clickhouse minio kafka-connect

log "provisioning private MinIO bucket (${STORAGE_BUCKET:-documents})"
dc run --rm minio-init

# --- 4. Database migration gate ----------------------------------------------
log "running Alembic migrations (gate: apps wait for this)"
dc run --rm migrate

# --- 5. Seed demo data (idempotent) ------------------------------------------
if [[ "${VPS_SKIP_SEED:-0}" != "1" ]]; then
  shopt -s nullglob
  seeds=("$ROOT_DIR"/database/postgres/seeds/*.sql)
  shopt -u nullglob
  for file in "${seeds[@]}"; do
    log "seeding $(basename "$file")"
    dc exec -T postgres psql -U workpulse -d workpulse -v ON_ERROR_STOP=1 < "$file" >/dev/null
  done
else
  log "VPS_SKIP_SEED=1: skipping demo seeds"
fi

# --- 6. Register Debezium CDC connector --------------------------------------
log "registering Debezium CDC connector against http://127.0.0.1:8083"
CONNECT_URL="http://127.0.0.1:8083" \
  CDC_POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
  CDC_FENCE_ENABLED=0 \
  bash "$ROOT_DIR/ops/cdc/register.sh"

# --- 7. Start application, workers, and Caddy edge proxy ---------------------
log "starting api, web, 5 workers, and caddy"
dc up -d --wait api web relay realtime notifications payroll cdc-sink caddy

# --- 8. Post-deploy HTTPS smoke check ----------------------------------------
if [[ "${VPS_SKIP_SMOKE:-0}" != "1" ]]; then
  log "waiting for HTTPS certificate & readiness at https://$APP_DOMAIN/readyz"
  deadline=$((SECONDS + 90))
  until curl -fsS "https://${APP_DOMAIN}/readyz" >/dev/null 2>&1; do
    if ((SECONDS >= deadline)); then
      log "Caddy logs (tail 40):"
      dc logs --tail=40 caddy || true
      fail "https://${APP_DOMAIN}/readyz did not respond within 90s (check port 80/443 firewall & DNS)"
    fi
    sleep 3
  done

  curl -fsS "https://${APP_DOMAIN}/healthz" >/dev/null
  curl -fsS "https://${APP_DOMAIN}/login" >/dev/null

  log "verifying HTTPS S3 endpoint at https://${S3_DOMAIN}/minio/health/live"
  s3_deadline=$((SECONDS + 60))
  until curl -fsS "https://${S3_DOMAIN}/minio/health/live" >/dev/null 2>&1; do
    if ((SECONDS >= s3_deadline)); then
      log "Caddy logs (tail 40):"
      dc logs --tail=40 caddy || true
      fail "https://${S3_DOMAIN}/minio/health/live did not respond within 60s"
    fi
    sleep 3
  done

  log "HTTPS smoke check passed (App + API + MinIO S3)!"
fi

cat <<EOF

====================================================================
 WorkPulse is LIVE!
====================================================================
 Web & API : https://${APP_DOMAIN}/login
 S3 (MinIO): https://${S3_DOMAIN}

 Seeded Demo Accounts (password: workpulse-dev):
   - admin@workpulse.test    (Admin)
   - hr@workpulse.test       (HR)
   - manager@workpulse.test  (Manager)
   - worker@workpulse.test   (Employee)
   - finance@workpulse.test  (Finance)

 Useful commands:
   Status : docker compose -p ${PROJECT_NAME} --env-file ${ENV_FILE} -f ${COMPOSE_FILE} ps
   Memory : docker stats --no-stream
   Logs   : docker compose -p ${PROJECT_NAME} --env-file ${ENV_FILE} -f ${COMPOSE_FILE} logs -f api
   Stop   : docker compose -p ${PROJECT_NAME} --env-file ${ENV_FILE} -f ${COMPOSE_FILE} down
====================================================================
EOF
