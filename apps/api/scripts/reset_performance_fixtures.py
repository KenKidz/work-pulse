import asyncio
import os
import sys
from datetime import date
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert

API_DIR = Path(__file__).resolve().parents[1]
os.chdir(API_DIR)
sys.path.insert(0, str(API_DIR))

from app.domains.employees.models import Employee, Employment  # noqa: E402
from app.domains.identity.credentials import hash_password  # noqa: E402
from app.domains.identity.models import User  # noqa: E402
from app.domains.performance.models import (  # noqa: E402
    EmployeeSkill,
    Goal,
    Review,
    ReviewFeedback,
    ReviewProvider,
    Skill,
)
from app.infrastructure.postgres.engine import (  # noqa: E402
    dispose_engine,
    get_session_factory,
)

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
MANAGER_EMPLOYEE_ID = UUID("00000000-0000-4000-8000-000000000023")

PEER_EMPLOYEE_ID = UUID("00000000-0000-4000-8000-000000000031")
PEER_EMPLOYMENT_ID = UUID("00000000-0000-4000-8000-000000000032")
PEER_USER_ID = UUID("00000000-0000-4000-8000-000000000033")
PEER_EMAIL = "peer@workpulse.test"
PEER_EMPLOYEE_CODE = "EMP-DEV03"
PEER_FIRST_NAME = "Parker"
PEER_LAST_NAME = "Peer"

DEPARTMENT_ID = UUID("00000000-0000-4000-8000-0000000d0003")
POSITION_ID = UUID("00000000-0000-4000-8000-0000000e0001")
LOCATION_ID = UUID("00000000-0000-4000-8000-0000000c0001")
HIRED_AT = date(2026, 1, 5)

DEV_PASSWORD = "workpulse-dev"


async def reset() -> None:
    password_hash = await hash_password(DEV_PASSWORD)
    async with get_session_factory()() as session:
        await session.execute(
            delete(ReviewFeedback).where(ReviewFeedback.tenant_id == TENANT_ID)
        )
        await session.execute(
            delete(ReviewProvider).where(ReviewProvider.tenant_id == TENANT_ID)
        )
        await session.execute(delete(Review).where(Review.tenant_id == TENANT_ID))
        await session.execute(delete(Goal).where(Goal.tenant_id == TENANT_ID))
        await session.execute(
            delete(EmployeeSkill).where(EmployeeSkill.tenant_id == TENANT_ID)
        )
        await session.execute(delete(Skill).where(Skill.tenant_id == TENANT_ID))
        await session.commit()

        await session.execute(
            pg_insert(Employee)
            .values(
                id=PEER_EMPLOYEE_ID,
                tenant_id=TENANT_ID,
                employee_code=PEER_EMPLOYEE_CODE,
                first_name=PEER_FIRST_NAME,
                last_name=PEER_LAST_NAME,
                email=PEER_EMAIL,
                phone=None,
                department_id=DEPARTMENT_ID,
                position_id=POSITION_ID,
                location_id=LOCATION_ID,
                manager_id=MANAGER_EMPLOYEE_ID,
                employment_type="full_time",
                status="active",
                hired_at=HIRED_AT,
                terminated_at=None,
            )
            .on_conflict_do_update(
                index_elements=[Employee.id],
                set_={
                    "employee_code": PEER_EMPLOYEE_CODE,
                    "first_name": PEER_FIRST_NAME,
                    "last_name": PEER_LAST_NAME,
                    "email": PEER_EMAIL,
                    "department_id": DEPARTMENT_ID,
                    "position_id": POSITION_ID,
                    "location_id": LOCATION_ID,
                    "manager_id": MANAGER_EMPLOYEE_ID,
                    "employment_type": "full_time",
                    "status": "active",
                    "hired_at": HIRED_AT,
                    "terminated_at": None,
                },
            )
        )
        await session.execute(
            delete(Employment)
            .where(Employment.tenant_id == TENANT_ID)
            .where(Employment.employee_id == PEER_EMPLOYEE_ID)
        )
        await session.execute(
            pg_insert(Employment).values(
                id=PEER_EMPLOYMENT_ID,
                tenant_id=TENANT_ID,
                employee_id=PEER_EMPLOYEE_ID,
                department_id=DEPARTMENT_ID,
                position_id=POSITION_ID,
                location_id=LOCATION_ID,
                employment_type="full_time",
                effective_from=HIRED_AT,
                effective_to=None,
            )
        )
        await session.execute(
            pg_insert(User)
            .values(
                id=PEER_USER_ID,
                tenant_id=TENANT_ID,
                email=PEER_EMAIL,
                role="employee",
                employee_id=PEER_EMPLOYEE_ID,
                password_hash=password_hash,
                active=True,
            )
            .on_conflict_do_update(
                index_elements=[User.id],
                set_={
                    "email": PEER_EMAIL,
                    "role": "employee",
                    "employee_id": PEER_EMPLOYEE_ID,
                    "password_hash": password_hash,
                    "active": True,
                },
            )
        )
        await session.commit()


async def main() -> None:
    try:
        await reset()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
