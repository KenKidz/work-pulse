from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.employees import models as employee_orm
from app.domains.employees.schemas import EmployeeStatus


class PostgresEmployeeUsage:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count_active_employees(self, tenant_id: UUID, department_id: UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(employee_orm.Employment)
            .join(
                employee_orm.Employee,
                employee_orm.Employment.employee_id == employee_orm.Employee.id,
            )
            .where(
                employee_orm.Employment.tenant_id == tenant_id,
                employee_orm.Employment.department_id == department_id,
                employee_orm.Employment.effective_to.is_(None),
                employee_orm.Employee.tenant_id == tenant_id,
                employee_orm.Employee.status.in_(
                    [EmployeeStatus.ACTIVE.value, EmployeeStatus.ON_LEAVE.value]
                ),
            )
        )
        return (await self._session.execute(stmt)).scalar_one()
