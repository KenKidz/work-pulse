import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete

API_DIR = Path(__file__).resolve().parents[1]
os.chdir(API_DIR)
sys.path.insert(0, str(API_DIR))

from app.domains.overtime.models import OvertimeRequest  # noqa: E402
from app.infrastructure.postgres.engine import (  # noqa: E402
    dispose_engine,
    get_session_factory,
)

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
WORKER_EMPLOYEE_ID = UUID("00000000-0000-4000-8000-000000000021")
MANAGER_EMPLOYEE_ID = UUID("00000000-0000-4000-8000-000000000023")


async def reset() -> None:
    async with get_session_factory()() as session:
        await session.execute(
            delete(OvertimeRequest)
            .where(OvertimeRequest.tenant_id == TENANT_ID)
            .where(
                OvertimeRequest.employee_id.in_(
                    (WORKER_EMPLOYEE_ID, MANAGER_EMPLOYEE_ID)
                )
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
