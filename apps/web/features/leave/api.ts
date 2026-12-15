import type { QueryClient } from "@tanstack/react-query";
import { getGetAttendanceBoardQueryKey } from "@workpulse/api-client/attendance";
import {
  getListLeaveBalancesQueryKey,
  getListLeaveRequestsQueryKey,
  getListLeaveTypesQueryKey,
} from "@workpulse/api-client/leave";

export const leaveRequestsQueryKey = [...getListLeaveRequestsQueryKey()];
export const leaveBalancesQueryKey = [...getListLeaveBalancesQueryKey()];
export const leaveTypesQueryKey = [...getListLeaveTypesQueryKey()];
export const attendanceBoardQueryKey = [...getGetAttendanceBoardQueryKey()];

export function invalidateLeaveRequests(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: leaveRequestsQueryKey });
}

export function invalidateLeaveBalances(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: leaveBalancesQueryKey });
}

export async function invalidateLeaveAggregates(queryClient: QueryClient): Promise<void> {
  await Promise.all([invalidateLeaveRequests(queryClient), invalidateLeaveBalances(queryClient)]);
}

export async function invalidateLeaveApprovalAggregates(queryClient: QueryClient): Promise<void> {
  await Promise.all([
    invalidateLeaveAggregates(queryClient),
    queryClient.invalidateQueries({ queryKey: attendanceBoardQueryKey }),
  ]);
}
