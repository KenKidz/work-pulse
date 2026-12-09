import type { ComponentProps } from "react";

import type { Badge } from "@/components/ui/badge";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";

import type { OvertimeRequestStatus, Role } from "./types";

type BadgeVariant = ComponentProps<typeof Badge>["variant"];

export const OVERTIME_MANAGER_STEP_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];
export const OVERTIME_HR_STEP_ROLES: Role[] = ["hr", "admin", "super_admin"];

export const overtimeStatusVariant: Record<OvertimeRequestStatus, BadgeVariant> = {
  requested: "warning",
  manager_approved: "secondary",
  hr_verified: "success",
  included_in_payroll: "muted",
  rejected: "destructive",
  withdrawn: "muted",
};

export function isOvertimeDeciding(status: OvertimeRequestStatus): boolean {
  return status === "requested" || status === "manager_approved";
}

export function isOvertimePayrollBound(status: OvertimeRequestStatus): boolean {
  return status === "hr_verified";
}

export function canWithdraw(status: OvertimeRequestStatus): boolean {
  return status === "requested" || status === "manager_approved";
}

export function isForbiddenError(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 403 || error.code === "forbidden");
}

export function overtimeEmployeeLabel(
  employeeId: string,
  directory: ReadonlyMap<string, string>,
  fallback: string,
): string {
  const name = directory.get(employeeId);
  return name !== undefined && name.length > 0 ? name : fallback;
}
