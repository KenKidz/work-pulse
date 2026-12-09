import { vi } from "vitest";

import { requestPageState } from "../leave/helpers";

export { apiError, renderWithClient, wireMutation, wireQuery } from "../leave/helpers";
export type { MutateFn } from "../leave/helpers";

export function notificationPageState(items: unknown[], overrides: Record<string, unknown> = {}) {
  return requestPageState(items, overrides);
}

export function unreadCountState(count: number, overrides: Record<string, unknown> = {}) {
  return {
    data: { data: { unread_count: count }, status: 200 },
    isPending: false,
    isError: false,
    error: null,
    refetch: vi.fn(),
    ...overrides,
  };
}
