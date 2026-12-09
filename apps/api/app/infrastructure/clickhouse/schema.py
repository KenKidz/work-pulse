from pathlib import Path

from clickhouse_connect.driver.client import Client

from app.infrastructure.clickhouse.client import (
    create_clickhouse_client,
    get_clickhouse_client,
)
from app.shared.logging import get_logger

_log = get_logger("clickhouse.schema")

_STARTUP_CONNECT_TIMEOUT_SECONDS = 1
_STARTUP_SEND_RECEIVE_TIMEOUT_SECONDS = 2
_STARTUP_QUERY_RETRIES = 0

_REPO_ROOT = Path(__file__).resolve().parents[5]
SCHEMA_PATH = _REPO_ROOT / "database" / "clickhouse" / "schema.sql"

PROJECTION_TABLES = (
    "dim_employee",
    "dim_assignment",
    "fact_overtime",
    "fact_attendance",
    "fact_leave",
)
PROJECTION_STATE_TABLE = "projection_state"
SCHEMA_TABLES = (*PROJECTION_TABLES, PROJECTION_STATE_TABLE)


def read_schema_statements(path: Path = SCHEMA_PATH) -> list[str]:
    source = path.read_text(encoding="utf-8")
    without_comments = "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith("--")
    )
    return [part.strip() for part in without_comments.split(";") if part.strip()]


def apply_clickhouse_schema(
    client: Client | None = None, *, path: Path = SCHEMA_PATH
) -> None:
    conn = client if client is not None else get_clickhouse_client()
    for statement in read_schema_statements(path):
        conn.command(statement)


def ensure_clickhouse_schema_best_effort() -> None:
    client: Client | None = None
    try:
        client = create_clickhouse_client(
            connect_timeout=_STARTUP_CONNECT_TIMEOUT_SECONDS,
            send_receive_timeout=_STARTUP_SEND_RECEIVE_TIMEOUT_SECONDS,
            query_retries=_STARTUP_QUERY_RETRIES,
        )
        apply_clickhouse_schema(client)
    except Exception as exc:  # noqa: BLE001 - best-effort by contract
        _log.warning("clickhouse_schema_unavailable", error=type(exc).__name__)
    finally:
        if client is not None:
            client.close()
