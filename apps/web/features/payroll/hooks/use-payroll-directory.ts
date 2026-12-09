"use client";

import { useListEmployees } from "@workpulse/api-client/employees";

import { useAuth } from "@/features/auth/components/AuthGate";

import { EMPLOYEE_DIRECTORY_ROLES } from "../labels";

export function usePayrollDirectory() {
  const { user } = useAuth();
  const canRead = EMPLOYEE_DIRECTORY_ROLES.includes(user.role);
  const query = useListEmployees({ page_size: 100 }, { query: { enabled: canRead } });

  const employees = query.data?.status === 200 ? query.data.data.items : [];
  const nameById = new Map(
    employees.map((employee) => [
      employee.id,
      `${employee.first_name} ${employee.last_name}`.trim(),
    ]),
  );

  return { canRead, employees, nameById };
}
