from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.employees import models as employee_orm
from app.domains.identity import models as user_orm
from app.domains.notifications.schemas import Recipient, SubjectFacts
from app.shared.logging import get_logger

_log = get_logger("notifications.directory")


def _display_name(first_name: str, last_name: str) -> str:
    return f"{first_name} {last_name}".strip()


class PostgresRecipientDirectory:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def subject_facts(
        self, tenant_id: UUID, employee_id: UUID
    ) -> SubjectFacts | None:
        stmt = select(
            employee_orm.Employee.first_name,
            employee_orm.Employee.last_name,
            employee_orm.Employee.manager_id,
        ).where(
            employee_orm.Employee.tenant_id == tenant_id,
            employee_orm.Employee.id == employee_id,
        )
        row = (await self._session.execute(stmt)).one_or_none()
        if row is None:
            return None
        return SubjectFacts(
            display_name=_display_name(row.first_name, row.last_name),
            manager_id=row.manager_id,
        )

    async def recipient(self, tenant_id: UUID, employee_id: UUID) -> Recipient | None:
        stmt = (
            select(
                user_orm.User.id,
                user_orm.User.email,
                employee_orm.Employee.first_name,
                employee_orm.Employee.last_name,
            )
            .join(
                employee_orm.Employee,
                employee_orm.Employee.id == user_orm.User.employee_id,
            )
            .where(
                user_orm.User.tenant_id == tenant_id,
                user_orm.User.employee_id == employee_id,
                user_orm.User.active.is_(True),
                employee_orm.Employee.tenant_id == tenant_id,
            )
            .order_by(user_orm.User.id.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        if not rows:
            return None
        if len(rows) > 1:
            _log.warning(
                "recipient_link_ambiguous",
                tenant_id=str(tenant_id),
                employee_id=str(employee_id),
                linked_accounts=len(rows),
            )
        row = rows[0]
        return Recipient(
            employee_id=employee_id,
            user_id=row.id,
            display_name=_display_name(row.first_name, row.last_name),
            account_address=row.email,
        )

    async def actor_display_name(self, tenant_id: UUID, actor_id: UUID) -> str | None:
        stmt = (
            select(employee_orm.Employee.first_name, employee_orm.Employee.last_name)
            .join(
                user_orm.User,
                user_orm.User.employee_id == employee_orm.Employee.id,
            )
            .where(
                user_orm.User.tenant_id == tenant_id,
                user_orm.User.id == actor_id,
                employee_orm.Employee.tenant_id == tenant_id,
            )
        )
        row = (await self._session.execute(stmt)).one_or_none()
        if row is None:
            return None
        return _display_name(row.first_name, row.last_name)
