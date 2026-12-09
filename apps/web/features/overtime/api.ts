import type { QueryClient } from "@tanstack/react-query";
import { getListOvertimeRequestsQueryKey } from "@workpulse/api-client/overtime";

export const overtimeRequestsQueryKey = [...getListOvertimeRequestsQueryKey()];

export function invalidateOvertimeRequests(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: overtimeRequestsQueryKey });
}
