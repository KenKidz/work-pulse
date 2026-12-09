"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useAuth } from "@/features/auth/components/AuthGate";

import { PAYROLL_OPERATOR_ROLES, PAYROLL_VIEW_ROLES } from "../labels";

export function usePayrollAccess() {
  const { user } = useAuth();
  const router = useRouter();
  const canView = PAYROLL_VIEW_ROLES.includes(user.role);
  const canOperate = PAYROLL_OPERATOR_ROLES.includes(user.role);

  useEffect(() => {
    if (!canView) {
      router.replace("/dashboard");
    }
  }, [canView, router]);

  return { user, canView, canOperate };
}
