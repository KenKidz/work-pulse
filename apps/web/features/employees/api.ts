import type { QueryClient } from "@tanstack/react-query";
import {
  getGetEmployeeQueryKey,
  getListEmployeesQueryKey,
  getListEmploymentsQueryKey,
} from "@workpulse/api-client/employees";

import { employeeDirectoryQueryKey } from "./hooks/use-employee-directory";

export const employeesQueryKey = [...getListEmployeesQueryKey()];

export function employeeDetailQueryKey(id: string): string[] {
  return [...getGetEmployeeQueryKey(id)];
}

export function employmentsQueryKey(id: string): string[] {
  return [...getListEmploymentsQueryKey(id)];
}

export async function invalidateEmployees(queryClient: QueryClient): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: employeesQueryKey }),
    queryClient.invalidateQueries({ queryKey: employeeDirectoryQueryKey }),
  ]);
}

export function invalidateEmployee(queryClient: QueryClient, id: string): Promise<void> {
  return queryClient.invalidateQueries({
    queryKey: employeeDetailQueryKey(id),
  });
}

export function invalidateEmployments(queryClient: QueryClient, id: string): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: employmentsQueryKey(id) });
}

export async function invalidateEmployeeAggregates(
  queryClient: QueryClient,
  id: string,
): Promise<void> {
  await Promise.all([
    invalidateEmployees(queryClient),
    invalidateEmployee(queryClient, id),
    invalidateEmployments(queryClient, id),
  ]);
}
