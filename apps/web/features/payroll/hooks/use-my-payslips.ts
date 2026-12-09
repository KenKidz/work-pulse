"use client";

import { useGetPayslip, useListMyPayslips } from "@workpulse/api-client/payroll";

import type { ListMyPayslipsParams } from "../types";

export function useMyPayslips(params?: ListMyPayslipsParams) {
  return useListMyPayslips(params);
}

export function useMyPayslip(id: string) {
  return useGetPayslip(id);
}
