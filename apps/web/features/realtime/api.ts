import type { QueryClient } from "@tanstack/react-query";
import { getGetRealtimeBoardQueryKey } from "@workpulse/api-client/realtime";

export const realtimeBoardQueryKey = [...getGetRealtimeBoardQueryKey()];

export const REALTIME_BOARD_REFRESH_MS = 60_000;

export function invalidateRealtimeBoard(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: realtimeBoardQueryKey });
}
