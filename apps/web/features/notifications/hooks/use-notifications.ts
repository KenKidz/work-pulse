import { useQueryClient } from "@tanstack/react-query";
import {
  useGetNotificationUnreadCount,
  useListNotifications,
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
} from "@workpulse/api-client/notifications";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { invalidateNotifications } from "../api";
import {
  sharedApiErrorMessage,
  useApiErrorTranslator,
  type SharedApiErrorTranslator,
} from "@/lib/api-errors";
import type { ListNotificationsParams } from "../types";

export function useNotifications(params?: ListNotificationsParams, enabled = true) {
  return useListNotifications(params, { query: { enabled } });
}

export function useUnreadCount() {
  return useGetNotificationUnreadCount({ query: { refetchOnWindowFocus: true } });
}

type NotificationErrorTranslator = (
  key: "notFound" | "unauthorized" | "validationError" | "generic",
) => string;

export function notificationLoadError(
  error: unknown,
  t: SharedApiErrorTranslator,
  fallback: string,
): string {
  return sharedApiErrorMessage(error, t) ?? fallback;
}

export function notificationErrorMessage(error: unknown, t: NotificationErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError) {
    switch (error.code) {
      case "notification_not_found":
        return t("notFound");
      case "unauthorized":
        return t("unauthorized");
      case "validation_error":
        return t("validationError");
      default:
        return t("generic");
    }
  }
  return t("generic");
}

export function useMarkReadAction() {
  const t = useTranslations("notifications.toasts");
  const errors = useApiErrorTranslator("notifications.errors");
  const queryClient = useQueryClient();
  return useMarkNotificationRead({
    mutation: {
      onSuccess: async () => {
        await invalidateNotifications(queryClient);
        toast.success(t("markedRead"));
      },
      onError: (error) => toast.error(notificationErrorMessage(error, errors)),
    },
  });
}

export function useMarkAllReadAction() {
  const t = useTranslations("notifications.toasts");
  const errors = useApiErrorTranslator("notifications.errors");
  const queryClient = useQueryClient();
  return useMarkAllNotificationsRead({
    mutation: {
      onSuccess: async () => {
        await invalidateNotifications(queryClient);
        toast.success(t("allMarkedRead"));
      },
      onError: (error) => toast.error(notificationErrorMessage(error, errors)),
    },
  });
}
