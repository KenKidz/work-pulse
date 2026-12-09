#!/usr/bin/env bash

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

if [[ ! -f "$ENV_FILE" ]]; then
  [[ -n "${APP_DOMAIN:-}" ]] || fail "APP_DOMAIN is required on first run (e.g. APP_DOMAIN=workpulse.example.com S3_DOMAIN=s3.workpulse.example.com bash ops/deploy/vps/deploy.sh)"
  [[ -n "${S3_DOMAIN:-}" ]] || fail "S3_DOMAIN is required on first run (e.g. APP_DOMAIN=workpulse.example.com S3_DOMAIN=s3.workpulse.example.com bash ops/deploy/vps/deploy.sh)"
  log "generating $ENV_FILE with random URL-safe credentials (APP_DOMAIN=$APP_DOMAIN)"

  old_umask="$(umask)"
  umask 077
  python3 - "$ENV_FILE" "$APP_DOMAIN" "$S3_DOMAIN" <<'PY'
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
  umask "$old_umask"
else
  log "reusing existing $ENV_FILE"
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

for key in APP_DOMAIN S3_DOMAIN POSTGRES_PASSWORD CLICKHOUSE_PASSWORD STORAGE_ACCESS_KEY STORAGE_SECRET_KEY; do
  value="${!key:-}"
  [[ -n "$value" ]] || fail "$key is empty in $ENV_FILE"
  if [[ "$value" == CHANGE_ME_* ]]; then
    fail "$key still holds a placeholder value in $ENV_FILE"
  fi
done

for domain_key in APP_DOMAIN S3_DOMAIN; do
  domain_value="${!domain_key}"
  if [[ "$domain_value" == *.example.com || "$domain_value" == "example.com" ]]; then
    fail "$domain_key still holds an example domain in $ENV_FILE"
  fi
done

for secret_key in POSTGRES_PASSWORD CLICKHOUSE_PASSWORD STORAGE_ACCESS_KEY STORAGE_SECRET_KEY; do
  if [[ "${!secret_key}" == "workpulse" ]]; then
    fail "$secret_key must not reuse the dev-only 'workpulse' credential in $ENV_FILE"
  fi
done

if [[ -n "${EXPECTED_APP_DOMAIN:-}" && "$APP_DOMAIN" != "$EXPECTED_APP_DOMAIN" ]]; then
  fail "APP_DOMAIN mismatch: $ENV_FILE has '$APP_DOMAIN' but prebuilt web image was built for '$EXPECTED_APP_DOMAIN'"
fi

dc() {
  docker compose -p "$PROJECT_NAME" --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

if [[ "${VPS_SKIP_BUILD:-0}" != "1" ]]; then
  log "building ${WORKPULSE_API_IMAGE:-workpulse-api:prod}"
  dc build api
  log "building ${WORKPULSE_WEB_IMAGE:-workpulse-web:prod} (NEXT_PUBLIC_API_URL=https://$APP_DOMAIN)"
  dc build web
else
  log "VPS_SKIP_BUILD=1: skipping image builds"
  if [[ -n "${WORKPULSE_API_IMAGE:-}" || -n "${WORKPULSE_WEB_IMAGE:-}" ]]; then
    log "pulling prebuilt images (${WORKPULSE_API_IMAGE:-workpulse-api:prod}, ${WORKPULSE_WEB_IMAGE:-workpulse-web:prod})"
    dc pull api web
  fi
fi

log "starting infrastructure (postgres, redis, kafka, clickhouse, minio, kafka-connect)"
dc up -d --wait postgres redis kafka clickhouse minio kafka-connect

log "provisioning private MinIO bucket (${STORAGE_BUCKET:-documents})"
dc run --rm minio-init

log "running Alembic migrations (gate: apps wait for this)"
dc run --rm migrate

if [[ "${VPS_SEED_DEMO:-0}" == "1" ]]; then
  shopt -s nullglob
  seeds=("$ROOT_DIR"/database/postgres/seeds/*.sql)
  shopt -u nullglob
  for file in "${seeds[@]}"; do
    log "seeding $(basename "$file")"
    dc exec -T postgres psql -U workpulse -d workpulse -v ON_ERROR_STOP=1 < "$file" >/dev/null
  done
else
  log "skipping demo seeds (set VPS_SEED_DEMO=1 explicitly for demo environments only)"
fi

log "registering Debezium CDC connector against http://127.0.0.1:8083"
CONNECT_URL="http://127.0.0.1:8083" \
  CDC_POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
  CDC_FENCE_ENABLED=0 \
  bash "$ROOT_DIR/ops/cdc/register.sh"

log "starting api, web, 5 workers, and caddy"
dc up -d --wait api web relay realtime notifications payroll cdc-sink caddy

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
EOF

if [[ "${VPS_SEED_DEMO:-0}" == "1" ]]; then
  cat <<'EOF'

 Seeded Demo Accounts (VPS_SEED_DEMO=1; password: workpulse-dev):
   - admin@workpulse.test    (Admin)
   - hr@workpulse.test       (HR)
   - manager@workpulse.test  (Manager)
   - worker@workpulse.test   (Employee)
   - finance@workpulse.test  (Finance)
EOF
fi

cat <<EOF

 Useful commands:
   Status : docker compose -p ${PROJECT_NAME} --env-file ${ENV_FILE} -f ${COMPOSE_FILE} ps
   Memory : docker stats --no-stream
   Logs   : docker compose -p ${PROJECT_NAME} --env-file ${ENV_FILE} -f ${COMPOSE_FILE} logs -f api
   Stop   : docker compose -p ${PROJECT_NAME} --env-file ${ENV_FILE} -f ${COMPOSE_FILE} down
====================================================================
EOF
