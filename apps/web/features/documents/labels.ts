import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";

import { sharedApiErrorMessage, type SharedApiErrorTranslator } from "@/lib/api-errors";

export type DocumentsErrorKey =
  | "typeNotAllowed"
  | "tooLarge"
  | "uploadNotCompleted"
  | "documentNotFound"
  | "employeeNotFound"
  | "forbidden"
  | "validation"
  | "notFound"
  | "generic";

export function documentsErrorMessage(
  error: unknown,
  t: (key: DocumentsErrorKey) => string,
  fallback?: string,
): string {
  const shared = sharedApiErrorMessage(error, t as unknown as SharedApiErrorTranslator);
  if (shared !== null) return shared;
  if (error instanceof ApiError) {
    switch (error.code) {
      case "document_type_not_allowed":
        return t("typeNotAllowed");
      case "document_too_large":
        return t("tooLarge");
      case "document_upload_not_completed":
        return t("uploadNotCompleted");
      case "document_not_found":
        return t("documentNotFound");
      case "employee_not_found":
        return t("employeeNotFound");
      case "forbidden":
        return t("forbidden");
      case "validation_error":
        return t("validation");
      default:
        if (error.status === 403) return t("forbidden");
        if (error.status === 404) return t("notFound");
        return fallback ?? t("generic");
    }
  }
  return fallback ?? t("generic");
}

export function isForbiddenError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403;
}
