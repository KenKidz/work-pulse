from datetime import datetime
from uuid import UUID

from app.domains.employees.schemas import CreateEmployee, EmploymentType
from app.domains.employees.service import EmployeeService
from app.domains.recruitment.repository import EmployeeHirePayload
from app.shared.identity import Identity, Role


class PostgresEmployeeHirePort:
    def __init__(self, employees: EmployeeService) -> None:
        self._employees = employees

    async def create_employee(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        payload: EmployeeHirePayload,
        now: datetime,
    ) -> UUID:
        identity = Identity(
            tenant_id=tenant_id,
            actor_id=actor_id,
            role=Role.HR,
            employee_id=None,
        )
        employee = await self._employees.create(
            identity,
            CreateEmployee(
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=payload.email,
                phone=payload.phone,
                department_id=payload.department_id,
                position_id=payload.position_id,
                location_id=payload.location_id,
                manager_id=payload.manager_id,
                employment_type=EmploymentType(payload.employment_type),
                hired_at=payload.hired_at,
                employee_code=payload.employee_code,
            ),
            now,
        )
        return employee.id
