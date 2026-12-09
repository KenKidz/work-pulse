import { useQueryClient } from "@tanstack/react-query";
import {
  logout,
  useChangePassword as useChangePasswordMutation,
  useGetCurrentUser,
  useLogin as useLoginMutation,
  useLogout as useLogoutMutation,
} from "@workpulse/api-client/auth";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import {
  sharedApiErrorMessage,
  useApiErrorTranslator,
  type SharedApiErrorTranslator,
} from "@/lib/api-errors";

export function useCurrentUser() {
  return useGetCurrentUser({ query: { retry: false } });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useLoginMutation({
    mutation: {
      onSuccess: async () => {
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
        queryClient.clear();
        router.push("/login");
        router.refresh();
      },
      onError: (error) => {
        toast.error(authErrorMessage(error, t));
      },
    },
  });
}

type AuthErrorTranslator = (key: "invalidCredentials" | "generic") => string;

export function authErrorMessage(error: unknown, t: AuthErrorTranslator): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError && error.code === "invalid_credentials") {
    return t("invalidCredentials");
  }
  return t("generic");
}

export type ChangePasswordFieldErrors = Partial<Record<"current_password" | "root", string>>;

type ChangePasswordErrorTranslator = (key: "invalidPassword" | "generic") => string;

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

export function useChangeOwnPassword() {
  const t = useTranslations("auth.changePassword");
  const queryClient = useQueryClient();
  const router = useRouter();
  return useChangePasswordMutation({
    mutation: {
      onSuccess: async () => {
        try {
          await logout();
        } catch {}
        queryClient.clear();
        toast.success(t("passwordChanged"));
        router.replace("/login");
        router.refresh();
      },
    },
  });
}
