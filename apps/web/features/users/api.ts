import type { QueryClient } from "@tanstack/react-query";
import { getListUsersQueryKey } from "@workpulse/api-client/users";

import { invalidateCurrentUser } from "@/features/auth/api";

export const usersQueryKey = [...getListUsersQueryKey()];

export function invalidateUsers(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: usersQueryKey });
}

export async function invalidateUserAggregates(queryClient: QueryClient): Promise<void> {
  await Promise.all([invalidateUsers(queryClient), invalidateCurrentUser(queryClient)]);
}
