import type { QueryClient } from "@tanstack/react-query";
import {
  getGetAttendanceBoardQueryKey,
  getListAttendanceRecordsQueryKey,
} from "@workpulse/api-client/attendance";
import { getGetCurrentEmployeeQueryKey } from "@workpulse/api-client/employees";
import { getListShiftsQueryKey } from "@workpulse/api-client/shifts";

export const attendanceBoardQueryKey = [...getGetAttendanceBoardQueryKey()];
export const attendanceRecordsQueryKey = [...getListAttendanceRecordsQueryKey()];
export const shiftsQueryKey = [...getListShiftsQueryKey()];

export function invalidateAttendanceBoard(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: attendanceBoardQueryKey });
}

export function invalidateAttendanceRecords(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: attendanceRecordsQueryKey });
}

export function invalidateShifts(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: shiftsQueryKey });
}

export async function invalidateAttendanceAggregates(queryClient: QueryClient): Promise<void> {
  await Promise.all([
    invalidateAttendanceBoard(queryClient),
    invalidateAttendanceRecords(queryClient),
  ]);
}

export function invalidateCurrentEmployee(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: currentEmployeeQueryKey });
}

export const currentEmployeeQueryKey = [...getGetCurrentEmployeeQueryKey()];
