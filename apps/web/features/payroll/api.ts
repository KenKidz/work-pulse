import type { QueryClient } from "@tanstack/react-query";
import {
  getGetPayrollConfigQueryKey,
  getGetPayrollRunQueryKey,
  getListPayrollDeductionsQueryKey,
  getListPayrollRunsQueryKey,
  getListMyPayslipsQueryKey,
  getListRunPayslipsQueryKey,
  getListRunTimesheetsQueryKey,
  getListSalariesQueryKey,
} from "@workpulse/api-client/payroll";

export const payrollConfigQueryKey = [...getGetPayrollConfigQueryKey()];
export const payrollDeductionsQueryKey = [...getListPayrollDeductionsQueryKey()];
export const payrollSalariesQueryKey = [...getListSalariesQueryKey()];
export const payrollRunsQueryKey = [...getListPayrollRunsQueryKey()];
export const payrollPayslipsQueryKey = [...getListMyPayslipsQueryKey()];

export function isPayrollPayslipQueryKey(queryKey: readonly unknown[]): boolean {
  const [root] = queryKey;
  if (typeof root !== "string") return false;
  const prefix = payrollPayslipsQueryKey[0];
  return typeof prefix === "string" && (root === prefix || root.startsWith(`${prefix}/`));
}

export function payrollRunQueryKey(id: string): readonly unknown[] {
  return [...getGetPayrollRunQueryKey(id)];
}

export function payrollRunTimesheetsQueryKey(id: string): readonly unknown[] {
  return [...getListRunTimesheetsQueryKey(id)];
}

export function payrollRunPayslipsQueryKey(id: string): readonly unknown[] {
  return [...getListRunPayslipsQueryKey(id)];
}

export function invalidatePayrollConfig(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: payrollConfigQueryKey });
}

export function invalidatePayrollDeductions(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: payrollDeductionsQueryKey });
}

export function invalidatePayrollSalaries(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: payrollSalariesQueryKey });
}

export async function invalidatePayrollRun(queryClient: QueryClient, id: string): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: payrollRunsQueryKey }),
    queryClient.invalidateQueries({ queryKey: payrollRunQueryKey(id) }),
    queryClient.invalidateQueries({ queryKey: payrollRunTimesheetsQueryKey(id) }),
    queryClient.invalidateQueries({ queryKey: payrollRunPayslipsQueryKey(id) }),
    queryClient.invalidateQueries({
      predicate: (query) => isPayrollPayslipQueryKey(query.queryKey),
    }),
  ]);
}

export async function invalidatePayrollRunSummary(
  queryClient: QueryClient,
  id: string,
): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: payrollRunsQueryKey }),
    queryClient.invalidateQueries({ queryKey: payrollRunQueryKey(id) }),
  ]);
}
