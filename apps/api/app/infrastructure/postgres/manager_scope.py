from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.employees import models as employee_orm


class PostgresEmployeeScope:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def visible_employee_ids(
        self, tenant_id: UUID, manager_employee_id: UUID | None
    ) -> Sequence[UUID]:
        if manager_employee_id is None:
            return ()
        stmt = (
            select(employee_orm.Employee.id)
            .where(
                employee_orm.Employee.tenant_id == tenant_id,
                or_(
                    employee_orm.Employee.id == manager_employee_id,
                    employee_orm.Employee.manager_id == manager_employee_id,
                ),
            )
            .order_by(employee_orm.Employee.id.asc())
        )
        return tuple((await self._session.execute(stmt)).scalars())


__all__ = ["PostgresEmployeeScope"]
