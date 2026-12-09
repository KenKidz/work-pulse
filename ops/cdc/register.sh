#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONNECT_URL="${CONNECT_URL:-http://localhost:8083}"
CONNECTOR_NAME="${CDC_CONNECTOR_NAME:-workpulse-cdc}"
SLOT_NAME="${CDC_SLOT_NAME:-workpulse_cdc}"
CLICKHOUSE_SERVICE="${CDC_CLICKHOUSE_SERVICE:-clickhouse}"
PROJECTION_DATABASE="${CDC_PROJECTION_DATABASE:-workpulse}"
CLICKHOUSE_USER="${CDC_CLICKHOUSE_USER:-workpulse}"
CLICKHOUSE_PASSWORD="${CDC_CLICKHOUSE_PASSWORD:-workpulse}"
CONNECTOR_PASSWORD="${CDC_POSTGRES_PASSWORD:-}"
FENCE_ENABLED="${CDC_FENCE_ENABLED:-1}"
CONNECTOR_FILE="$ROOT_DIR/ops/cdc/connector.json"
SCHEMA_FILE="$ROOT_DIR/database/clickhouse/schema.sql"

if ! command -v curl >/dev/null 2>&1; then
  echo "cdc: 'curl' is required to reach the Kafka Connect REST API." >&2
  exit 1
fi

if [[ ! "$PROJECTION_DATABASE" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
  echo "cdc: invalid CDC_PROJECTION_DATABASE '$PROJECTION_DATABASE'" >&2
  exit 1
fi

PYTHON="${PYTHON:-$ROOT_DIR/apps/api/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3 || true)"
fi
if [[ -z "$PYTHON" || ! -x "$PYTHON" ]]; then
  echo "cdc: python3 (or apps/api/.venv/bin/python) is required to parse the connector config." >&2
  exit 1
fi


config_json="$(CDC_CONNECTOR_PASSWORD="$CONNECTOR_PASSWORD" \
  "$PYTHON" - "$CONNECTOR_FILE" "$SLOT_NAME" <<'PY'
import json
import os
import sys
from pathlib import Path

path, slot = sys.argv[1], sys.argv[2]
password = os.environ.get("CDC_CONNECTOR_PASSWORD", "")
try:
    payload = json.loads(Path(path).read_text())
    config = payload["config"]
    config["slot.name"] = slot
    config["publication.name"] = slot
    if password:
        config["database.password"] = password
except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
    print(f"cdc: cannot read the connector config from {path}: {exc}", file=sys.stderr)
    raise SystemExit(1)
print(json.dumps(config))
PY
)"

deadline=$((SECONDS + 60))
until curl -fsS "$CONNECT_URL/" >/dev/null 2>&1; do
  if ((SECONDS >= deadline)); then
    echo "cdc: Kafka Connect REST is not answering at $CONNECT_URL" >&2
    exit 1
  fi
  sleep 1
done

status="$(curl -s -o /dev/null -w '%{http_code}' \
  "$CONNECT_URL/connectors/$CONNECTOR_NAME")"
if [[ "$status" == "200" ]]; then
  printf '%s' "$config_json" | curl -fsS -X PUT \
    -H 'Content-Type: application/json' \
    --data-binary @- \
    "$CONNECT_URL/connectors/$CONNECTOR_NAME/config" >/dev/null
  echo "cdc: updated connector '$CONNECTOR_NAME' at $CONNECT_URL"
else
  if [[ "$FENCE_ENABLED" == "1" ]]; then
    if docker compose --project-directory "$ROOT_DIR" ps --status running --services 2>/dev/null \
      | grep -qx "$CLICKHOUSE_SERVICE"; then
      docker compose --project-directory "$ROOT_DIR" exec -T "$CLICKHOUSE_SERVICE" \
        clickhouse-client \
        --user "$CLICKHOUSE_USER" \
        --password "$CLICKHOUSE_PASSWORD" \
        --query "CREATE DATABASE IF NOT EXISTS ${PROJECTION_DATABASE}"
      docker compose --project-directory "$ROOT_DIR" exec -T "$CLICKHOUSE_SERVICE" \
        clickhouse-client \
        --user "$CLICKHOUSE_USER" \
        --password "$CLICKHOUSE_PASSWORD" \
        --database "$PROJECTION_DATABASE" \
        --multiquery \
        < "$SCHEMA_FILE"
      docker compose --project-directory "$ROOT_DIR" exec -T "$CLICKHOUSE_SERVICE" \
        clickhouse-client \
        --user "$CLICKHOUSE_USER" \
        --password "$CLICKHOUSE_PASSWORD" \
        --query "INSERT INTO ${PROJECTION_DATABASE}.projection_state
(key, ready, updated_at)
VALUES ('reports', 0, now64(6))" </dev/null
      echo "cdc: seeded projection_state ready=0 in ${PROJECTION_DATABASE}"
    else
      echo "cdc: ${CLICKHOUSE_SERVICE} is not running — skipping the readiness seed." >&2
      echo "cdc: start it with 'make clickhouse-up' (or clickhouse-test-up) first." >&2
    fi
  else
    echo "cdc: readiness fence disabled (CDC_FENCE_ENABLED=0); the deployed sink owns it." >&2
  fi

  payload="$(printf '{"name":"%s","config":%s}' "$CONNECTOR_NAME" "$config_json")"
  printf '%s' "$payload" | curl -fsS -X POST \
    -H 'Content-Type: application/json' \
    --data-binary @- \
    "$CONNECT_URL/connectors" >/dev/null
  echo "cdc: created connector '$CONNECTOR_NAME' at $CONNECT_URL"
fi

deadline=$((SECONDS + 120))
while true; do
  if status_json="$(curl -fsS "$CONNECT_URL/connectors/$CONNECTOR_NAME/status" 2>/dev/null)"; then
    if printf '%s' "$status_json" | grep -q '"state":"FAILED"'; then
      printf '%s\n' "$status_json" >&2
      echo "cdc: connector '$CONNECTOR_NAME' is FAILED" >&2
      exit 1
    fi
    total="$(printf '%s' "$status_json" | grep -o '"state":' | wc -l || true)"
    running="$(printf '%s' "$status_json" | grep -o '"state":"RUNNING"' | wc -l || true)"
    if [[ "$running" -eq "$total" && "$total" -ge 2 ]]; then
      printf '%s\n' "$status_json"
      break
    fi
  fi
  if ((SECONDS >= deadline)); then
    echo "cdc: connector '$CONNECTOR_NAME' did not reach RUNNING" >&2
    exit 1
  fi
  sleep 1
done
