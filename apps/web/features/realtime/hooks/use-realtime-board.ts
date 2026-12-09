"use client";

import { useGetRealtimeBoard } from "@workpulse/api-client/realtime";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";

import { REALTIME_BOARD_REFRESH_MS } from "../api";

export function useRealtimeBoard(enabled: boolean) {
  return useGetRealtimeBoard({
    query: { enabled, refetchInterval: REALTIME_BOARD_REFRESH_MS },
  });
}

export function isForbiddenError(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 403 || error.code === "forbidden");
}
