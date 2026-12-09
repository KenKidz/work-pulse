#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
API_DIR="$ROOT_DIR/apps/api"
PYTHON="$API_DIR/.venv/bin/python"
BOOTSTRAP="localhost:9093" # the kafka-test service the Makefile brings up
CLICKHOUSE_URL="http://workpulse:workpulse@127.0.0.1:8124/workpulse_test"
export CLICKHOUSE_URL
CDC_PROJECTION_DATABASE=""
CDC_CONNECT_URL="http://localhost:8084"
CDC_SLOT_NAME="workpulse_cdc_test"
CDC_SINK_METRICS_PORT=0
export CDC_PROJECTION_DATABASE CDC_CONNECT_URL CDC_SLOT_NAME CDC_SINK_METRICS_PORT

if [[ ! -x "$PYTHON" ]]; then
  echo "full-hop: missing $PYTHON — run 'make install' first." >&2
  exit 1
fi

LOG_DIR="$(mktemp -d)"
RELAY_LOG="$LOG_DIR/relay.log"
REALTIME_LOG="$LOG_DIR/realtime.log"
PAYROLL_LOG="$LOG_DIR/payroll.log"
CDC_SINK_LOG="$LOG_DIR/cdc-sink.log"
RELAY_PID=""
REALTIME_PID=""
PAYROLL_PID=""
CDC_SINK_PID=""

dump_logs() {
  echo "full-hop: is kafka-test (:9093) up? (make check-e2e owns its startup)" >&2
  echo "full-hop: relay log (tail):" >&2
  tail -n 40 "$RELAY_LOG" >&2 || true
  echo "full-hop: realtime log (tail):" >&2
  tail -n 40 "$REALTIME_LOG" >&2 || true
  echo "full-hop: payroll log (tail):" >&2
  tail -n 40 "$PAYROLL_LOG" >&2 || true
  echo "full-hop: cdc sink log (tail):" >&2
  tail -n 40 "$CDC_SINK_LOG" >&2 || true
}

stop_worker() {
  local pid="$1"
  [[ -n "$pid" ]] || return 0
  kill -TERM "$pid" 2>/dev/null || return 0
  (sleep 5; kill -KILL "$pid" 2>/dev/null) &
  local watchdog=$!
  wait "$pid" 2>/dev/null || true
  kill "$watchdog" 2>/dev/null || true
  wait "$watchdog" 2>/dev/null || true
}

cleanup() {
  local status=$?
  trap - EXIT
  set +e
  stop_worker "$CDC_SINK_PID"
  stop_worker "$PAYROLL_PID"
  stop_worker "$REALTIME_PID"
  stop_worker "$RELAY_PID"
  if ((status != 0)) && [[ -n "$RELAY_PID$REALTIME_PID$PAYROLL_PID$CDC_SINK_PID" ]]; then
    dump_logs
  fi
  rm -rf "$LOG_DIR"
  exit "$status"
}
trap cleanup EXIT

wait_for_line() {
  local name="$1" pid="$2" log="$3" pattern="$4"
  local deadline=$((SECONDS + 90))
  until grep -q "$pattern" "$log" 2>/dev/null; do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "full-hop: $name exited before logging '${pattern}'" >&2
      exit 1
    fi
    if ((SECONDS >= deadline)); then
      echo "full-hop: timed out waiting for $name '${pattern}'" >&2
      exit 1
    fi
    sleep 0.2
  done
}

assert_no_other_workers() {
  local pids filtered pid
  if ! command -v pgrep >/dev/null 2>&1; then
    echo "full-hop: 'pgrep' is required to check for concurrent workers." >&2
    exit 1
  fi
  pids="$(pgrep -f 'workers\.(relay|realtime|payroll|cdc_sink)\.main' || true)"
  if [[ -n "$pids" && -d /proc ]]; then
    filtered=""
    while IFS= read -r pid; do
      [[ -n "$pid" ]] || continue
      if grep -qs 'kubepods' "/proc/$pid/cgroup" 2>/dev/null; then
        continue
      fi
      filtered+="$pid "
    done <<<"$pids"
    pids="${filtered% }"
  fi
  if [[ -n "$pids" ]]; then
    echo "full-hop: another relay/realtime/payroll/cdc-sink worker is already running:" >&2
    echo "full-hop:   $(echo "$pids" | tr '\n' ' ')" >&2
    echo "full-hop: stop 'make dev-relay' / 'make dev-realtime' / 'make" >&2
    echo "full-hop: dev-payroll' / 'make dev-cdc-sink' (or" >&2
    echo "full-hop: a leaked worker from an earlier gate) before running the hop." >&2
    exit 1
  fi
}

assert_no_existing_api() {
  if "$PYTHON" -c 'import socket, sys
sock = socket.socket()
sock.settimeout(0.2)
sys.exit(0 if sock.connect_ex(("127.0.0.1", 8000)) == 0 else 1)'; then
    echo "full-hop: an API is already listening on :8000. Playwright would" >&2
    echo "full-hop: reuse it with a different ClickHouse URL than this run's" >&2
    echo "full-hop: CDC sink. Stop 'make dev-api' (or the stray" >&2
    echo "full-hop: uvicorn) before running the hop." >&2
    exit 1
  fi
}

assert_dev_outbox_is_clean() {
  local unpublished
  if ! unpublished="$(
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" - <<'PY'
import asyncio

from sqlalchemy import func, select

from app.infrastructure.postgres.engine import (
    dispose_engine,
    get_session_factory,
)
from app.infrastructure.postgres.models_outbox import EventOutboxRow


async def count_unpublished() -> int:
    async with get_session_factory()() as session:
        stmt = (
            select(func.count())
            .select_from(EventOutboxRow)
            .where(EventOutboxRow.published_at.is_(None))
        )
        return (await session.execute(stmt)).scalar_one()


async def main() -> None:
    try:
        print(await count_unpublished())
    finally:
        await dispose_engine()


asyncio.run(main())
PY
  )"; then
    echo "full-hop: could not read the dev event_outbox (is the dev database up?)" >&2
    exit 1
  fi
  if [[ ! "$unpublished" =~ ^[0-9]+$ ]]; then
    echo "full-hop: unexpected outbox check output: '$unpublished'" >&2
    exit 1
  fi
  if ((unpublished != 0)); then
    echo "full-hop: $unpublished unpublished event_outbox row(s) in the dev database." >&2
    echo "full-hop: drain them with 'make dev-relay' first so the gate measures" >&2
    echo "full-hop: the live transition, not historical backlog drain." >&2
    exit 1
  fi
}

reset_leave_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" - <<'PY'
import asyncio
from uuid import UUID

from sqlalchemy import delete

from app.domains.leave.models import LeaveBalance, LeaveRequest
from app.infrastructure.postgres.engine import (
    dispose_engine,
    get_session_factory,
)

WORKER_EMPLOYEE_ID = UUID("00000000-0000-4000-8000-000000000021")


async def reset() -> None:
    async with get_session_factory()() as session:
        await session.execute(
            delete(LeaveRequest).where(
                LeaveRequest.employee_id == WORKER_EMPLOYEE_ID
            )
        )
        await session.execute(
            delete(LeaveBalance).where(
                LeaveBalance.employee_id == WORKER_EMPLOYEE_ID
            )
        )
        await session.commit()


async def main() -> None:
    try:
        await reset()
    finally:
        await dispose_engine()


asyncio.run(main())
PY
  ); then
    echo "full-hop: could not reset the seeded worker's leave fixtures" >&2
    exit 1
  fi
}

reset_notification_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" - <<'PY'
import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, select

from app.infrastructure.postgres.engine import (
    dispose_engine,
    get_session_factory,
)
from app.infrastructure.postgres.models_notifications import (
    NotificationDeliveryRow,
    NotificationRow,
)

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
WORKER_EMPLOYEE_ID = UUID("00000000-0000-4000-8000-000000000021")
WORKER_USER_ID = UUID("00000000-0000-4000-8000-000000000013")

FIXTURES = (
    (
        "leave_approved",
        "E2E fixture: leave approved",
        "Your seeded leave request was approved.",
    ),
    (
        "leave_requested",
        "E2E fixture: leave request",
        "A leave request is waiting for a decision.",
    ),
    (
        "attendance_late",
        "E2E fixture: late check-in",
        "A late check-in was recorded for the seeded worker.",
    ),
)


async def reset() -> None:
    async with get_session_factory()() as session:
        recipient_rows = (
            select(NotificationRow.id)
            .where(NotificationRow.tenant_id == TENANT_ID)
            .where(
                NotificationRow.recipient_employee_id == WORKER_EMPLOYEE_ID
            )
        )
        await session.execute(
            delete(NotificationDeliveryRow).where(
                NotificationDeliveryRow.notification_id.in_(recipient_rows)
            )
        )
        await session.execute(
            delete(NotificationRow)
            .where(NotificationRow.tenant_id == TENANT_ID)
            .where(
                NotificationRow.recipient_employee_id == WORKER_EMPLOYEE_ID
            )
        )

        now = datetime.now(UTC)
        for index, (kind, subject, body) in enumerate(FIXTURES):
            session.add(
                NotificationRow(
                    tenant_id=TENANT_ID,
                    event_id=f"e2e-notification-inbox-{index + 1}",
                    event_type="e2e.fixture",
                    kind=kind,
                    recipient_employee_id=WORKER_EMPLOYEE_ID,
                    recipient_user_id=WORKER_USER_ID,
                    subject=subject,
                    body=body,
                    created_at=now - timedelta(minutes=index),
                )
            )
        await session.commit()


async def main() -> None:
    try:
        await reset()
    finally:
        await dispose_engine()


asyncio.run(main())
PY
  ); then
    echo "full-hop: could not reset the seeded worker's notification fixtures" >&2
    exit 1
  fi
}

reset_payroll_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" scripts/reset_payroll_fixtures.py
  ); then
    echo "full-hop: could not reset the seeded tenant's payroll fixtures" >&2
    exit 1
  fi
}

reset_overtime_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" scripts/reset_overtime_fixtures.py
  ); then
    echo "full-hop: could not reset the seeded overtime fixtures" >&2
    exit 1
  fi
}

reset_recruitment_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" scripts/reset_recruitment_fixtures.py
  ); then
    echo "full-hop: could not reset the seeded recruitment fixtures" >&2
    exit 1
  fi
}

reset_performance_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    PYTHONPATH="../..:." "$PYTHON" scripts/reset_performance_fixtures.py
  ); then
    echo "full-hop: could not reset the performance fixtures" >&2
    exit 1
  fi
}

reset_reports_fixtures() {
  if ! (
    cd "$API_DIR" || exit 1
    env KAFKA_BOOTSTRAP_SERVERS="$BOOTSTRAP" PYTHONPATH="../..:." "$PYTHON" - <<'PY'
import asyncio
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from aiokafka import AIOKafkaConsumer, TopicPartition
from sqlalchemy import delete

from app.config import get_settings
import app.domains.organizations.models  # noqa: F401 - registers FK targets
from app.domains.attendance.models import AttendanceRecord
from app.domains.employees.models import Employee, Employment
from app.domains.leave.models import LeaveRequest
from app.domains.overtime.models import OvertimeRequest
from app.infrastructure.clickhouse.client import create_clickhouse_client
from app.infrastructure.clickhouse.schema import SCHEMA_TABLES
from app.infrastructure.postgres.engine import (
    dispose_engine,
    get_session_factory,
)
from app.infrastructure.postgres.repositories.leave import (
    PostgresLeaveRepository,
)

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
EMPLOYEE_ID = UUID("00000000-0000-4000-8000-00000000e2e1")
WORKER_USER_ID = UUID("00000000-0000-4000-8000-000000000013")
MANAGER_USER_ID = UUID("00000000-0000-4000-8000-000000000014")
HR_USER_ID = UUID("00000000-0000-4000-8000-000000000012")
DEPARTMENT_ID = UUID("00000000-0000-4000-8000-0000000d0005")  # People Ops
POSITION_ID = UUID("00000000-0000-4000-8000-0000000e0004")  # HR Specialist
LOCATION_ID = UUID("00000000-0000-4000-8000-0000000c0002")  # Berlin Office
EMPLOYMENT_ID = UUID("00000000-0000-4000-8000-00000000e2e2")
OVERTIME_ID = UUID("00000000-0000-4000-8000-0000000f0001")
ATTENDANCE_ID = UUID("00000000-0000-4000-8000-0000000a0001")
LEAVE_REQUEST_ID = UUID("00000000-0000-4000-8000-0000000b0001")
LEAVE_TYPE_TOPIC = "workpulse.cdc.leave_types"

OVERTIME_HOURS = Decimal("2.50")
HIRED_AT = date(2024, 1, 15)
WORK_DATE = date(2026, 6, 15)
LEAVE_START = date(2026, 6, 20)


def _truncate(client: Any) -> None:
    for table in SCHEMA_TABLES:
        client.command(f"TRUNCATE TABLE IF EXISTS {table}")


def reset_projection() -> None:
    """Clear the canonical CDC projection so this run proves itself.

    `clickhouse-test` survives across compose invocations, and a prior run's
    facts (including a month-partitioned leave row) can otherwise satisfy the
    non-empty checks or double-count. The sink applies the DDL afterward.
    """
    client = create_clickhouse_client()
    try:
        _truncate(client)
    finally:
        client.close()


async def reset_oltp_rows() -> UUID:
    """Write the OLTP rows real Debezium captures for the reports fixture.

    The captured columns carry the same ids, dates, hours and approved leave
    the spec asserts. Direct rows keep the API write path unchanged and avoid
    synthetic outbox events for data no endpoint created.
    """
    async with get_session_factory()() as session:
        for model in (LeaveRequest, AttendanceRecord, OvertimeRequest, Employment):
            await session.execute(
                delete(model).where(
                    model.tenant_id == TENANT_ID,
                    model.employee_id == EMPLOYEE_ID,
                )
            )
        await session.execute(
            delete(Employee).where(
                Employee.tenant_id == TENANT_ID,
                Employee.id == EMPLOYEE_ID,
            )
        )

        types = await PostgresLeaveRepository(session).ensure_leave_types(TENANT_ID)
        annual = next(item for item in types if str(item.code) == "annual")

        now = datetime.now(UTC)
        session.add(
            Employee(
                id=EMPLOYEE_ID,
                tenant_id=TENANT_ID,
                employee_code="EMP-E2E01",
                first_name="E2E",
                last_name="Projection",
                email="e2e.projection@workpulse.test",
                department_id=DEPARTMENT_ID,
                position_id=POSITION_ID,
                location_id=LOCATION_ID,
                employment_type="full_time",
                status="active",
                hired_at=HIRED_AT,
                terminated_at=None,
            )
        )
        await session.flush()
        session.add(
            Employment(
                id=EMPLOYMENT_ID,
                tenant_id=TENANT_ID,
                employee_id=EMPLOYEE_ID,
                department_id=DEPARTMENT_ID,
                position_id=POSITION_ID,
                location_id=LOCATION_ID,
                employment_type="full_time",
                effective_from=HIRED_AT,
                effective_to=None,
            )
        )
        session.add(
            OvertimeRequest(
                id=OVERTIME_ID,
                tenant_id=TENANT_ID,
                employee_id=EMPLOYEE_ID,
                work_date=WORK_DATE,
                hours=OVERTIME_HOURS,
                status="hr_verified",
                approved_by=MANAGER_USER_ID,
                approved_at=now,
                verified_by=HR_USER_ID,
                verified_at=now,
            )
        )
        session.add(
            AttendanceRecord(
                id=ATTENDANCE_ID,
                tenant_id=TENANT_ID,
                employee_id=EMPLOYEE_ID,
                workday=WORK_DATE,
                checked_in_at=datetime(2026, 6, 15, 9, 0, tzinfo=UTC),
                checked_out_at=datetime(2026, 6, 15, 16, 30, tzinfo=UTC),
                work_mode="onsite",
                late=False,
                minutes_late=None,
                shift_id=None,
                duration_minutes=450,
            )
        )
        session.add(
            LeaveRequest(
                id=LEAVE_REQUEST_ID,
                tenant_id=TENANT_ID,
                employee_id=EMPLOYEE_ID,
                leave_type_id=annual.id,
                start_date=LEAVE_START,
                end_date=LEAVE_START + timedelta(days=1),
                days=2,
                status="approved",
                decided_by=MANAGER_USER_ID,
                decided_at=now,
            )
        )
        await session.commit()
        return annual.id


async def wait_for_leave_type_capture(leave_type_id: UUID) -> None:
    """Wait until Debezium has published the annual leave-type row.

    The sink warms its reference dictionary from the topic at startup; if the
    connector has not produced the row yet, a leave fact could land on the
    bounded `unknown` fallback. This bounded wait makes the fixture's ordering
    explicit instead of relying on a sleep.
    """
    settings = get_settings()
    consumer = AIOKafkaConsumer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=None,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    await consumer.start()
    partition = TopicPartition(LEAVE_TYPE_TOPIC, 0)
    try:
        consumer.assign([partition])
        await consumer.seek_to_beginning(partition)
        deadline = asyncio.get_running_loop().time() + 60.0
        while asyncio.get_running_loop().time() < deadline:
            batches = await consumer.getmany(timeout_ms=500)
            for messages in batches.values():
                for message in messages:
                    try:
                        payload = json.loads(message.value or b"")
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        continue
                    source = payload.get("source") or {}
                    if source.get("table") != "leave_types":
                        continue
                    row = payload.get("after") or payload.get("before") or {}
                    if (
                        row.get("id") == str(leave_type_id)
                        and row.get("code") == "annual"
                    ):
                        return
        raise SystemExit(
            "full-hop: Debezium did not publish the annual leave-type row"
        )
    finally:
        await consumer.stop()


async def run_fixture() -> None:
    try:
        annual_id = await reset_oltp_rows()
        await wait_for_leave_type_capture(annual_id)
    finally:
        await dispose_engine()


def main() -> None:
    reset_projection()
    asyncio.run(run_fixture())


main()
PY
  ); then
    echo "full-hop: could not write the reports projection fixtures" >&2
    exit 1
  fi
}

assert_no_other_workers
assert_no_existing_api
assert_dev_outbox_is_clean
reset_leave_fixtures
reset_notification_fixtures
reset_payroll_fixtures
reset_overtime_fixtures
reset_recruitment_fixtures
reset_performance_fixtures
reset_reports_fixtures

(
  cd "$API_DIR"
  exec env KAFKA_BOOTSTRAP_SERVERS="$BOOTSTRAP" PYTHONPATH="../..:." \
    "$PYTHON" -m workers.relay.main
) >"$RELAY_LOG" 2>&1 &
RELAY_PID=$!

(
  cd "$API_DIR"
  exec env KAFKA_BOOTSTRAP_SERVERS="$BOOTSTRAP" PYTHONPATH="../..:." \
    "$PYTHON" -m workers.realtime.main
) >"$REALTIME_LOG" 2>&1 &
REALTIME_PID=$!

(
  cd "$API_DIR"
  exec env PYTHONPATH="../..:." "$PYTHON" -m workers.payroll.main
) >"$PAYROLL_LOG" 2>&1 &
PAYROLL_PID=$!

(
  cd "$API_DIR"
  exec env KAFKA_BOOTSTRAP_SERVERS="$BOOTSTRAP" CLICKHOUSE_URL="$CLICKHOUSE_URL" \
    CDC_PROJECTION_DATABASE="$CDC_PROJECTION_DATABASE" \
    CDC_CONNECT_URL="$CDC_CONNECT_URL" CDC_SLOT_NAME="$CDC_SLOT_NAME" \
    CDC_SINK_METRICS_PORT="$CDC_SINK_METRICS_PORT" \
    PYTHONPATH="../..:." "$PYTHON" -m workers.cdc_sink.main
) >"$CDC_SINK_LOG" 2>&1 &
CDC_SINK_PID=$!

wait_for_line relay "$RELAY_PID" "$RELAY_LOG" relay_started
wait_for_line realtime "$REALTIME_PID" "$REALTIME_LOG" realtime_consumer_started
wait_for_line payroll "$PAYROLL_PID" "$PAYROLL_LOG" payroll_worker_started
wait_for_line cdcsink "$CDC_SINK_PID" "$CDC_SINK_LOG" cdc_sink_started

cd "$ROOT_DIR"
npx playwright test
