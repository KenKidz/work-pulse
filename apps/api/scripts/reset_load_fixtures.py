import argparse
import asyncio
import json
import os
import secrets
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from uuid_utils.compat import uuid7

API_DIR = Path(__file__).resolve().parents[1]
os.chdir(API_DIR)
sys.path.insert(0, str(API_DIR))

from app.config import get_settings  # noqa: E402
from app.domains.attendance.models import AttendanceRecord  # noqa: E402
from app.domains.employees.models import Employee, Employment  # noqa: E402
from app.domains.identity.credentials import (  # noqa: E402
    hash_password,
    new_session_token,
    session_token_hash,
)
from app.domains.identity.models import Session, User  # noqa: E402
from app.infrastructure.postgres.engine import (  # noqa: E402
    dispose_engine,
    get_session_factory,
)
from app.infrastructure.postgres.models_outbox import EventOutboxRow  # noqa: E402

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
DEPARTMENT_ID = UUID("00000000-0000-4000-8000-0000000d0003")
POSITION_ID = UUID("00000000-0000-4000-8000-0000000e0001")
LOCATION_ID = UUID("00000000-0000-4000-8000-0000000c0001")
HIRED_AT = date(2026, 1, 5)

USER_COUNT = int(os.environ.get("LOAD_USER_COUNT", "50"))


def employee_id(index: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-00000001{index:04d}")


def employment_id(index: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-00000002{index:04d}")


def user_id(index: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-00000003{index:04d}")


def email(index: int) -> str:
    return f"load-{index:02d}@workpulse.test"


def employee_code(index: int) -> str:
    return f"EMP-LOAD{index:02d}"


def _all_employee_ids() -> list[UUID]:
    return [employee_id(i) for i in range(1, USER_COUNT + 1)]


async def _purge_synthetic_facts(session) -> None:
    ids = _all_employee_ids()
    str_ids = [str(value) for value in ids]
    outbox_employee = EventOutboxRow.payload["data"]["employee_id"].astext

    await session.execute(
        delete(AttendanceRecord)
        .where(AttendanceRecord.tenant_id == TENANT_ID)
        .where(AttendanceRecord.employee_id.in_(ids))
    )
    await session.execute(
        delete(EventOutboxRow)
        .where(EventOutboxRow.tenant_id == TENANT_ID)
        .where(outbox_employee.in_(str_ids))
    )
    await session.execute(
        delete(Session)
        .where(Session.tenant_id == TENANT_ID)
        .where(Session.user_id.in_([user_id(i) for i in range(1, USER_COUNT + 1)]))
    )


def _assert_development_target() -> None:
    settings = get_settings()
    if settings.environment in {"development", "test"}:
        return
    if os.environ.get("LOAD_FIXTURES_ALLOW_NONDEV") == "1":
        return
    raise SystemExit(
        "reset_load_fixtures: refusing to run against "
        f"environment={settings.environment!r}; set LOAD_FIXTURES_ALLOW_NONDEV=1 "
        "only for a disposable load-test database."
    )


async def provision() -> None:
    _assert_development_target()
    settings = get_settings()
    password_hash = await hash_password(secrets.token_urlsafe(32))
    manager = employee_id(1)
    async with get_session_factory()() as session:
        await _purge_synthetic_facts(session)

        for index in range(1, USER_COUNT + 1):
            reports_to = None if index == 1 else manager
            employee = {
                "id": employee_id(index),
                "tenant_id": TENANT_ID,
                "employee_code": employee_code(index),
                "first_name": f"Load{index:02d}",
                "last_name": "Synthetic",
                "email": email(index),
                "phone": None,
                "department_id": DEPARTMENT_ID,
                "position_id": POSITION_ID,
                "location_id": LOCATION_ID,
                "manager_id": reports_to,
                "employment_type": "full_time",
                "status": "active",
                "hired_at": HIRED_AT,
                "terminated_at": None,
            }
            await session.execute(
                pg_insert(Employee)
                .values(**employee)
                .on_conflict_do_update(index_elements=[Employee.id], set_=employee)
            )

        for index in range(1, USER_COUNT + 1):
            account = {
                "id": user_id(index),
                "tenant_id": TENANT_ID,
                "email": email(index),
                "role": "manager" if index == 1 else "employee",
                "employee_id": employee_id(index),
                "password_hash": password_hash,
                "active": True,
            }
            await session.execute(
                pg_insert(User)
                .values(**account)
                .on_conflict_do_update(index_elements=[User.id], set_=account)
            )

        await session.execute(
            delete(Employment)
            .where(Employment.tenant_id == TENANT_ID)
            .where(Employment.employee_id.in_(_all_employee_ids()))
        )
        for index in range(1, USER_COUNT + 1):
            await session.execute(
                pg_insert(Employment).values(
                    id=employment_id(index),
                    tenant_id=TENANT_ID,
                    employee_id=employee_id(index),
                    department_id=DEPARTMENT_ID,
                    position_id=POSITION_ID,
                    location_id=LOCATION_ID,
                    employment_type="full_time",
                    effective_from=HIRED_AT,
                    effective_to=None,
                )
            )

        now = datetime.now(UTC)
        expires_at = now + timedelta(days=settings.session_ttl_days)
        session_payload: list[dict[str, str]] = []
        for index in range(1, USER_COUNT + 1):
            token = new_session_token()
            await session.execute(
                pg_insert(Session).values(
                    id=uuid7(),
                    tenant_id=TENANT_ID,
                    user_id=user_id(index),
                    token_hash=session_token_hash(token),
                    created_at=now,
                    expires_at=expires_at,
                )
            )
            session_payload.append({"email": email(index), "token": token})

        await session.commit()

        sessions_file = os.environ.get("LOAD_SESSIONS_FILE")
        if sessions_file:
            target = Path(sessions_file)
            target.write_text(json.dumps({"sessions": session_payload}))
            target.chmod(0o600)


async def cleanup() -> None:
    _assert_development_target()
    async with get_session_factory()() as session:
        await _purge_synthetic_facts(session)
        ids = _all_employee_ids()
        await session.execute(
            delete(Employment)
            .where(Employment.tenant_id == TENANT_ID)
            .where(Employment.employee_id.in_(ids))
        )
        await session.execute(
            delete(User)
            .where(User.tenant_id == TENANT_ID)
            .where(User.id.in_([user_id(i) for i in range(1, USER_COUNT + 1)]))
        )
        await session.execute(
            delete(Employee)
            .where(Employee.tenant_id == TENANT_ID)
            .where(Employee.id.in_(ids))
        )
        await session.commit()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="only remove the synthetic attendance/outbox/session rows",
    )
    args = parser.parse_args()
    try:
        if args.cleanup:
            await cleanup()
        else:
            await provision()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
