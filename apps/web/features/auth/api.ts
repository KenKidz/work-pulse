import type { QueryClient } from "@tanstack/react-query";
import { getGetCurrentUserQueryKey } from "@workpulse/api-client/auth";

export const currentUserQueryKey = [...getGetCurrentUserQueryKey()];

export function invalidateCurrentUser(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: currentUserQueryKey });
}
