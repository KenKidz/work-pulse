"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useGetPayrollConfig, useUpdatePayrollConfig } from "@workpulse/api-client/payroll";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { useApiErrorTranslator } from "@/lib/api-errors";

import { invalidatePayrollConfig } from "../api";
import { payrollErrorMessage } from "../errors";

export function usePayrollConfig(enabled = true) {
  return useGetPayrollConfig({ query: { enabled } });
}

export function usePayrollConfigUpdate() {
  const t = useTranslations("payroll.toasts");
  const errors = useApiErrorTranslator("payroll.errors");
  const queryClient = useQueryClient();
  return useUpdatePayrollConfig({
    mutation: {
      onSuccess: async () => {
        await invalidatePayrollConfig(queryClient);
        toast.success(t("configSaved"));
      },
      onError: (error) => toast.error(payrollErrorMessage(error, errors)),
    },
  });
}
