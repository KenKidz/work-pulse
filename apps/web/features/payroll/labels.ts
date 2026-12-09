import type { ComponentProps } from "react";

import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";

import type { Badge } from "@/components/ui/badge";

import type { PayrollDeductionKind, PayrollRunStatus, PayslipStatus, Role } from "./types";

type BadgeVariant = ComponentProps<typeof Badge>["variant"];

export { PAYROLL_OPERATOR_ROLES, PAYROLL_VIEW_ROLES } from "./roles";

export const EMPLOYEE_DIRECTORY_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export const payrollRunStatusVariant: Record<PayrollRunStatus, BadgeVariant> = {
  queued: "muted",
  calculating: "warning",
  calculated: "secondary",
  finalized: "success",
  failed: "destructive",
};

export const payslipStatusVariant: Record<PayslipStatus, BadgeVariant> = {
  provisional: "warning",
  issued: "success",
  superseded: "muted",
};

export const DEDUCTION_KINDS: PayrollDeductionKind[] = ["percent_of_base", "fixed_amount"];

export function isRunInProgress(status: PayrollRunStatus): boolean {
  return status === "queued" || status === "calculating";
}

export function canFinalizeRun(status: PayrollRunStatus): boolean {
  return status === "calculated";
}

export function canRecalculateRun(status: PayrollRunStatus): boolean {
  return status === "calculated" || status === "failed";
}

export function canAddBonus(status: PayrollRunStatus): boolean {
  return status === "calculated";
}

export function isPayrollNotFoundError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

export function isRunCalculated(status: PayrollRunStatus): boolean {
  return status === "calculated" || status === "finalized";
}
