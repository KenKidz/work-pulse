/**
 * Auth data hooks — thin wrappers over the generated client hooks.
 *
 * `useCurrentUser` never retries: a 401 is a final answer (the session is
 * gone), not a transient failure. Login invalidates the current-user cache so
 * the dashboard shell refetches with the fresh cookie; logout clears the whole
 * cache — every cached surface is tenant/user-scoped and must not leak into
 * the next session, and a failed logout toasts the pinned error message (the
 * session survives; the account menu has already closed by then).
 * `ApiError.code` maps to static, user-facing messages
 * (`.ai/conventions.md`); login failures stay on the page (spec AC13).
 */

import { useQueryClient } from "@tanstack/react-query";
import {
  logout,
  useChangePassword as useChangePasswordMutation,
  useGetCurrentUser,
  useLogin as useLoginMutation,
  useLogout as useLogoutMutation,
} from "@workpulse/api-client";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import {
  sharedApiErrorMessage,
  useApiErrorTranslator,
  type SharedApiErrorTranslator,
} from "@/lib/api-errors";

/** The signed-in user — the session resolves exactly like every API call. */
export function useCurrentUser() {
  // Never retry: a 401 is a final answer (the session is gone), and transient
  // failures render an explicit Retry control in AuthGate without logging out.
  return useGetCurrentUser({ query: { retry: false } });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useLoginMutation({
    mutation: {
      onSuccess: async () => {
        // Every cached surface is tenant/user-scoped: clear the previous
        // session's rows wholesale so the next login can never be served
        // them, exactly like the logout path.
        queryClient.clear();
      },
    },
  });
}

export function useSignOut() {
  const t = useApiErrorTranslator("auth.errors");
  const queryClient = useQueryClient();
  const router = useRouter();
  return useLogoutMutation({
    mutation: {
      onSuccess: async () => {
        // Cached employees/attendance/users belong to the signed-out session.
        queryClient.clear();
        router.push("/login");
        router.refresh();
      },
      onError: (error) => {
        // Same pattern as the organization mutation hooks: the pinned message,
        // never the raw error. The user stays signed in on a failed logout.
        toast.error(authErrorMessage(error, t));
      },
    },
  });
}

type AuthErrorTranslator = (key: "invalidCredentials" | "generic") => string;

/** A stable, user-facing message per auth failure (never the raw error). */
export function authErrorMessage(error: unknown, t: AuthErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError && error.code === "invalid_credentials") {
    return t("invalidCredentials");
  }
  return t("generic");
}

export type ChangePasswordFieldErrors = Partial<
  Record<"current_password" | "root", string>
>;

type ChangePasswordErrorTranslator = (key: "invalidPassword" | "generic") => string;

/** Map a password-change API failure to the field it belongs to. */
export function changePasswordFieldErrors(
  error: unknown,
  t: ChangePasswordErrorTranslator,
): ChangePasswordFieldErrors {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return { root: shared };
  if (error instanceof ApiError && error.code === "invalid_password") {
    return { current_password: t("invalidPassword") };
  }
  return { root: t("generic") };
}

/**
 * Self-service password change — revokes every session server-side, clears the
 * stale cookie via the idempotent logout so proxy.ts won't bounce `/login` back
 * to `/dashboard`, clears the query cache, and routes to `/login`.
 */
export function useChangeOwnPassword() {
  const t = useTranslations("auth.changePassword");
  const queryClient = useQueryClient();
  const router = useRouter();
  return useChangePasswordMutation({
    mutation: {
      onSuccess: async () => {
        try {
          await logout();
        } catch {
          // Best-effort cookie clear; AuthGate still self-heals on 401.
        }
        queryClient.clear();
        toast.success(t("passwordChanged"));
        router.replace("/login");
        router.refresh();
      },
    },
  });
}
