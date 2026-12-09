"use client";

import { useMemo } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useGetCurrentEmployee, useListEmployees } from "@workpulse/api-client/employees";
import {
  useApproveOvertimeRequest,
  useCreateOvertimeRequest,
  useListOvertimeRequests,
  useRejectOvertimeRequest,
  useVerifyOvertimeRequest,
  useWithdrawOvertimeRequest,
} from "@workpulse/api-client/overtime";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { invalidateOvertimeRequests } from "../api";
import {
  sharedApiErrorMessage,
  useApiErrorTranslator,
  type SharedApiErrorTranslator,
} from "@/lib/api-errors";
import { isOvertimeDeciding, isOvertimePayrollBound } from "../labels";
import type { ListOvertimeRequestsParams } from "../types";

export const OVERTIME_POLL_INTERVAL = 2500;

export const OVERTIME_POLL_SLOW_INTERVAL = 15000;

type OvertimeEmptyPoll = "fast" | "slow";

type OvertimeListOptions = {
  enabled?: boolean;
  pollWhenEmpty?: OvertimeEmptyPoll;
};

export function useOvertimeRequests(
  params?: ListOvertimeRequestsParams,
  { enabled = true, pollWhenEmpty }: OvertimeListOptions = {},
) {
  return useListOvertimeRequests(params, {
    query: {
      enabled,
      refetchInterval: (query) => {
        const response = query.state.data;
        if (response === undefined || response.status !== 200) return false;
        const items = response.data.items;
        if (items.some((request) => isOvertimeDeciding(request.status))) {
          return OVERTIME_POLL_INTERVAL;
        }
        if (items.some((request) => isOvertimePayrollBound(request.status))) {
          return OVERTIME_POLL_SLOW_INTERVAL;
        }
        if (pollWhenEmpty === "fast") return OVERTIME_POLL_INTERVAL;
        if (pollWhenEmpty === "slow") return OVERTIME_POLL_SLOW_INTERVAL;
        return false;
      },
    },
  });
}

export function useOvertimeDirectory({
  enabled = true,
  hasEmployeeLink = true,
}: {
  enabled?: boolean;
  hasEmployeeLink?: boolean;
} = {}): ReadonlyMap<string, string> {
  const employeesQuery = useListEmployees({ page_size: 100 }, { query: { enabled } });
  const meQuery = useGetCurrentEmployee({
    query: { enabled: enabled && hasEmployeeLink },
  });

  return useMemo(() => {
    const names = new Map<string, string>();
    const employees = employeesQuery.data?.status === 200 ? employeesQuery.data.data.items : [];
    for (const employee of employees) {
      names.set(employee.id, `${employee.first_name} ${employee.last_name}`.trim());
    }
    const me = meQuery.data?.status === 200 ? meQuery.data.data : null;
    if (me !== null) {
      names.set(me.id, `${me.first_name} ${me.last_name}`.trim());
    }
    return names;
  }, [employeesQuery.data, meQuery.data]);
}

export type OvertimeFieldName = "work_date" | "hours" | "reason" | "root";

export type OvertimeFieldErrors = Partial<Record<OvertimeFieldName, string>>;

type FieldErrorTranslator = (
  key:
    | "overlaps"
    | "futureDate"
    | "employeeNotActive"
    | "employeeNotFound"
    | "forbiddenClaim"
    | "generic",
) => string;

export function overtimeFieldErrors(error: unknown, t: FieldErrorTranslator): OvertimeFieldErrors {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return { root: shared };
  if (error instanceof ApiError) {
    switch (error.code) {
      case "overtime_overlaps":
        return { work_date: t("overlaps") };
      case "overtime_work_date_in_future":
        return { work_date: t("futureDate") };
      case "employee_not_active":
        return { root: t("employeeNotActive") };
      case "employee_not_found":
        return { root: t("employeeNotFound") };
      case "forbidden":
        return { root: t("forbiddenClaim") };
      default:
        return { root: error.message };
    }
  }
  return { root: t("generic") };
}

type DecisionErrorTranslator = (
  key:
    | "selfDecision"
    | "notRequested"
    | "notManagerApproved"
    | "notOpen"
    | "requestNotFound"
    | "generic",
) => string;

export function overtimeDecisionError(error: unknown, t: DecisionErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError) {
    switch (error.code) {
      case "forbidden":
        return t("selfDecision");
      case "overtime_not_requested":
        return t("notRequested");
      case "overtime_not_manager_approved":
        return t("notManagerApproved");
      case "overtime_not_open":
        return t("notOpen");
      case "overtime_request_not_found":
        return t("requestNotFound");
      default:
        if (error.status === 403) return t("selfDecision");
        if (error.status === 404) return t("requestNotFound");
        return error.message;
    }
  }
  return t("generic");
}

type WithdrawErrorTranslator = (
  key: "forbiddenWithdraw" | "notOpen" | "requestNotFound" | "generic",
) => string;

export function overtimeWithdrawError(error: unknown, t: WithdrawErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError) {
    switch (error.code) {
      case "forbidden":
        return t("forbiddenWithdraw");
      case "overtime_not_open":
        return t("notOpen");
      case "overtime_request_not_found":
        return t("requestNotFound");
      default:
        if (error.status === 403) return t("forbiddenWithdraw");
        if (error.status === 404) return t("requestNotFound");
        return error.message;
    }
  }
  return t("generic");
}

type ErrorTranslator = (key: "generic") => string;

function errorMessage(error: unknown, t: ErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  return error instanceof ApiError ? error.message : t("generic");
}

export function useCreateOvertimeAction() {
  const t = useTranslations("overtime.toasts");
  const errors = useApiErrorTranslator("overtime.errors");
  const queryClient = useQueryClient();
  return useCreateOvertimeRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateOvertimeRequests(queryClient);
        toast.success(t("submitted"));
      },
      onError: (error) => toast.error(errorMessage(error, errors)),
    },
  });
}

export function useApproveOvertimeAction() {
  const t = useTranslations("overtime.toasts");
  const errors = useApiErrorTranslator("overtime.errors");
  const queryClient = useQueryClient();
  return useApproveOvertimeRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateOvertimeRequests(queryClient);
        toast.success(t("approved"));
      },
      onError: (error) => toast.error(errorMessage(error, errors)),
    },
  });
}

export function useVerifyOvertimeAction() {
  const t = useTranslations("overtime.toasts");
  const errors = useApiErrorTranslator("overtime.errors");
  const queryClient = useQueryClient();
  return useVerifyOvertimeRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateOvertimeRequests(queryClient);
        toast.success(t("verified"));
      },
      onError: (error) => toast.error(errorMessage(error, errors)),
    },
  });
}

export function useRejectOvertimeAction() {
  const t = useTranslations("overtime.toasts");
  const errors = useApiErrorTranslator("overtime.errors");
  const queryClient = useQueryClient();
  return useRejectOvertimeRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateOvertimeRequests(queryClient);
        toast.success(t("rejected"));
      },
      onError: (error) => toast.error(errorMessage(error, errors)),
    },
  });
}

export function useWithdrawOvertimeAction() {
  const t = useTranslations("overtime.toasts");
  const errors = useApiErrorTranslator("overtime.errors");
  const queryClient = useQueryClient();
  return useWithdrawOvertimeRequest({
    mutation: {
      onSuccess: async () => {
        await invalidateOvertimeRequests(queryClient);
        toast.success(t("withdrawn"));
      },
      onError: (error) => toast.error(errorMessage(error, errors)),
    },
  });
}
