import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, update

API_DIR = Path(__file__).resolve().parents[1]
os.chdir(API_DIR)
sys.path.insert(0, str(API_DIR))

from app.domains.payroll.models import (  # noqa: E402
    PayrollBonus,
    PayrollConfig,
    PayrollDeductionLine,
    PayrollRun,
    PayrollTimesheet,
    Payslip,
    PayslipDeductionLine,
    SalaryRecord,
)
from app.infrastructure.postgres.engine import (  # noqa: E402
    dispose_engine,
    get_session_factory,
)

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")


async def reset() -> None:
    async with get_session_factory()() as session:
        await session.execute(
            update(PayrollRun)
            .where(PayrollRun.tenant_id == TENANT_ID)
            .values(supersedes_run_id=None, superseded_by_run_id=None)
        )
        for model in (
            PayslipDeductionLine,
            Payslip,
            PayrollTimesheet,
            PayrollBonus,
            PayrollRun,
            SalaryRecord,
            PayrollDeductionLine,
            PayrollConfig,
        ):
            await session.execute(delete(model).where(model.tenant_id == TENANT_ID))
        await session.commit()


async def main() -> None:
    try:
        await reset()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
