import { useQueryClient } from "@tanstack/react-query";
import { useGetCurrentEmployee } from "@workpulse/api-client/employees";
import {
  useApproveLeaveRequest,
  useCreateLeaveRequest,
  useListLeaveBalances,
  useListLeaveRequests,
  useListLeaveTypes,
  useRejectLeaveRequest,
  useWithdrawLeaveRequest,
} from "@workpulse/api-client/leave";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { useEmployeeDirectory } from "@/features/employees/hooks/use-employee-directory";
import { sharedApiErrorMessage, type SharedApiErrorTranslator } from "@/lib/api-errors";

import { invalidateLeaveAggregates, invalidateLeaveApprovalAggregates } from "../api";
import type { ListLeaveBalancesParams, ListLeaveRequestsParams } from "../types";

export function useLeaveRequests(params?: ListLeaveRequestsParams, enabled = true) {
  return useListLeaveRequests(params, { query: { enabled } });
}

export function useLeaveBalances(params?: ListLeaveBalancesParams, enabled = true) {
  return useListLeaveBalances(params, { query: { enabled } });
}

export function useLeaveTypes(enabled = true) {
  return useListLeaveTypes({ query: { enabled } });
}

export function useLeaveDirectory({
  enabled = true,
  hasEmployeeLink = true,
}: {
  enabled?: boolean;
  hasEmployeeLink?: boolean;
} = {}) {
  const employees = useEmployeeDirectory(enabled);
  const me = useGetCurrentEmployee({
    query: { enabled: enabled && hasEmployeeLink },
  });
  return { employees, me };
}

type ErrorTranslator = (key: "generic") => string;

export function errorMessage(error: unknown, t: ErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  return t("generic");
}

export function leaveLoadError(
  error: unknown,
  t: SharedApiErrorTranslator,
  fallback: string,
): string {
  return sharedApiErrorMessage(error, t) ?? fallback;
}

export function isForbiddenError(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 403 || error.code === "forbidden");
}

export type LeaveFieldName = "leave_type_id" | "start_date" | "end_date" | "root";

export type LeaveFieldErrors = Partial<Record<LeaveFieldName, string>>;

type LeaveErrorTranslator = (
  key:
    | "overlaps"
    | "startTooOld"
    | "insufficientBalance"
    | "typeNotFound"
    | "employeeNotActive"
    | "employeeNotFound"
    | "forbiddenRequest"
    | "validationError"
    | "generic",
) => string;

export function leaveFieldErrors(error: unknown, t: LeaveErrorTranslator): LeaveFieldErrors {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return { root: shared };
  if (error instanceof ApiError) {
    switch (error.code) {
      case "leave_overlaps":
        return { start_date: t("overlaps") };
      case "leave_start_too_old":
        return { start_date: t("startTooOld") };
      case "leave_insufficient_balance":
        return { root: t("insufficientBalance") };
      case "leave_type_not_found":
        return { leave_type_id: t("typeNotFound") };
      case "employee_not_active":
        return { root: t("employeeNotActive") };
      case "employee_not_found":
        return { root: t("employeeNotFound") };
      case "forbidden":
        return { root: t("forbiddenRequest") };
      case "validation_error":
        return { root: t("validationError") };
      default:
        return { root: t("generic") };
    }
  }
  return { root: t("generic") };
}

type DecisionErrorTranslator = (
  key:
    | "selfDecision"
    | "notPending"
    | "balanceChanged"
    | "requestNotFound"
    | "validationError"
    | "generic",
) => string;

export function leaveDecisionError(error: unknown, t: DecisionErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError) {
    switch (error.code) {
      case "forbidden":
        return t("selfDecision");
      case "leave_not_pending":
        return t("notPending");
      case "leave_insufficient_balance":
        return t("balanceChanged");
      case "leave_request_not_found":
        return t("requestNotFound");
      case "validation_error":
        return t("validationError");
      default:
        return t("generic");
    }
  }
  return t("generic");
}

type WithdrawErrorTranslator = (
  key: "forbiddenWithdraw" | "notPending" | "requestNotFound" | "validationError" | "generic",
) => string;

export function leaveWithdrawError(error: unknown, t: WithdrawErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError) {
    switch (error.code) {
      case "forbidden":
        return t("forbiddenWithdraw");
      case "leave_not_pending":
        return t("notPending");
      case "leave_request_not_found":
        return t("requestNotFound");
      case "validation_error":
        return t("validationError");
      default:
        return t("generic");
    }
  }
  return t("generic");
}

export function useCreateLeaveAction() {
  const t = useTranslations("leave.toasts");
  const queryClient = useQueryClient();
  return useCreateLeaveRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateLeaveAggregates(queryClient);
        toast.success(t("submitted"));
      },
    },
  });
}

export function useApproveLeaveAction() {
  const t = useTranslations("leave.toasts");
  const queryClient = useQueryClient();
  return useApproveLeaveRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateLeaveApprovalAggregates(queryClient);
        toast.success(t("approved"));
      },
    },
  });
}

export function useRejectLeaveAction() {
  const t = useTranslations("leave.toasts");
  const queryClient = useQueryClient();
  return useRejectLeaveRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateLeaveAggregates(queryClient);
        toast.success(t("rejected"));
      },
    },
  });
}

export function useWithdrawLeaveAction() {
  const t = useTranslations("leave.toasts");
  const queryClient = useQueryClient();
  return useWithdrawLeaveRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateLeaveAggregates(queryClient);
        toast.success(t("withdrawn"));
      },
    },
  });
}
