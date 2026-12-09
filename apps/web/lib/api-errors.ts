import { useTranslations } from "next-intl";

import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";

export type SharedApiErrorKey = "rateLimited" | "dependencyUnavailable";

export type SharedApiErrorTranslator = (key: SharedApiErrorKey) => string;

export function sharedApiErrorKey(error: unknown): SharedApiErrorKey | null {
  if (!(error instanceof ApiError)) return null;
  if (error.code === "rate_limited") return "rateLimited";
  if (error.code === "dependency_unavailable") return "dependencyUnavailable";
  if (error.code === null || error.code === undefined || error.code === "") {
    if (error.status === 429) return "rateLimited";
    if (error.status === 503) return "dependencyUnavailable";
  }
  return null;
}

export function sharedApiErrorMessage(error: unknown, t: SharedApiErrorTranslator): string | null {
  const key = sharedApiErrorKey(error);
  return key === null ? null : t(key);
}

export function useApiErrorTranslator<Key extends string = string>(
  namespace: string,
): (key: Key | SharedApiErrorKey) => string {
  const feature = useTranslations(namespace as never) as unknown as (key: string) => string;
  const shared = useTranslations("common.errors") as SharedApiErrorTranslator;
  return (key: Key | SharedApiErrorKey) =>
    key === "rateLimited" || key === "dependencyUnavailable"
      ? shared(key as SharedApiErrorKey)
      : feature(key);
}
