import type { QueryClient } from "@tanstack/react-query";

import type { ReportKind, ReportParams } from "./types";

export const reportsQueryRoot = ["reports"] as const;

export function reportsQueryKey(kind: ReportKind, params: ReportParams) {
  return [...reportsQueryRoot, kind, params] as const;
}

export function invalidateReports(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: reportsQueryRoot });
}
