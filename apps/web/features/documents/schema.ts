import { z } from "zod";

import type { DocumentCategory } from "./types";
import { isCalendarDate } from "./dates";

export const MAX_DOCUMENT_SIZE_BYTES = 20 * 1024 * 1024;

export const DOCUMENT_CONTENT_TYPES = ["application/pdf", "image/png", "image/jpeg"] as const;

export type DocumentContentType = (typeof DOCUMENT_CONTENT_TYPES)[number];

export function isAllowedContentType(value: string): value is DocumentContentType {
  return (DOCUMENT_CONTENT_TYPES as readonly string[]).includes(value);
}

export const DOCUMENT_CATEGORIES: DocumentCategory[] = [
  "contract",
  "identification",
  "certification",
  "other",
];

export function isDocumentCategory(value: string): value is DocumentCategory {
  return (DOCUMENT_CATEGORIES as readonly string[]).includes(value);
}

export type DocumentValidationKey =
  | "titleRequired"
  | "titleTooLong"
  | "categoryRequired"
  | "expiryInvalid"
  | "fileRequired"
  | "fileType"
  | "fileTooLarge"
  | "fileNameTooLong";

type DocumentValidation = (key: DocumentValidationKey) => string;

export function documentMetadataSchema(t: DocumentValidation) {
  return z.object({
    title: z.string().trim().min(1, t("titleRequired")).max(200, t("titleTooLong")),
    category: z.string().trim().refine(isDocumentCategory, t("categoryRequired")),
    expiry_date: z
      .string()
      .trim()
      .refine((value) => value === "" || isCalendarDate(value), t("expiryInvalid")),
  });
}

export type DocumentMetadataValues = z.input<ReturnType<typeof documentMetadataSchema>>;

export function documentUploadSchema(t: DocumentValidation) {
  return documentMetadataSchema(t).extend({
    file: z
      .custom<File | null>((value) => value instanceof File, t("fileRequired"))
      .superRefine((file, ctx) => {
        if (!(file instanceof File)) return;
        if (!isAllowedContentType(file.type)) {
          ctx.addIssue({ code: z.ZodIssueCode.custom, message: t("fileType") });
          return;
        }
        if (file.size < 1 || file.size > MAX_DOCUMENT_SIZE_BYTES) {
          ctx.addIssue({ code: z.ZodIssueCode.custom, message: t("fileTooLarge") });
          return;
        }
        if (file.name.length > 255) {
          ctx.addIssue({ code: z.ZodIssueCode.custom, message: t("fileNameTooLong") });
        }
      }),
  });
}

export type DocumentUploadValues = z.input<ReturnType<typeof documentUploadSchema>>;
