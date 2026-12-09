from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel


class Role(StrEnum):
    EMPLOYEE = "employee"
    MANAGER = "manager"
    HR = "hr"
    FINANCE = "finance"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class Identity(BaseModel):
    tenant_id: UUID
    actor_id: UUID
    role: Role
    employee_id: UUID | None = None
