import type { QueryClient } from "@tanstack/react-query";
import {
  getGetNotificationUnreadCountQueryKey,
  getListNotificationsQueryKey,
} from "@workpulse/api-client/notifications";

export const notificationsQueryKey = [...getListNotificationsQueryKey()];
export const unreadCountQueryKey = [...getGetNotificationUnreadCountQueryKey()];

export async function invalidateNotifications(queryClient: QueryClient): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: notificationsQueryKey }),
    queryClient.invalidateQueries({ queryKey: unreadCountQueryKey }),
  ]);
}
