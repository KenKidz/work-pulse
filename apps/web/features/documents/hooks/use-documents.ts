"use client";

import { useCallback } from "react";
import { keepPreviousData, useQueryClient } from "@tanstack/react-query";
import {
  downloadDocument,
  useCreateDocument,
  useCreateDocumentUpload,
  useDeleteDocument,
  useListDocuments,
  useUpdateDocument,
} from "@workpulse/api-client/documents";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { useApiErrorTranslator } from "@/lib/api-errors";

import { invalidateDocuments } from "../api";
import { documentsErrorMessage } from "../labels";
import type { ListDocumentsParams } from "../types";

export function useDocuments(employeeId: string, params?: ListDocumentsParams) {
  return useListDocuments(employeeId, params, {
    query: { placeholderData: keepPreviousData },
  });
}

export function useDocumentUploadIntent() {
  return useCreateDocumentUpload();
}

export function useDocumentCreate(employeeId: string) {
  const t = useTranslations("documents.toasts");
  const errors = useApiErrorTranslator("documents.errors");
  const queryClient = useQueryClient();
  return useCreateDocument({
    mutation: {
      onSuccess: async () => {
        await invalidateDocuments(queryClient, employeeId);
        toast.success(t("uploaded"));
      },
      onError: (error) => toast.error(documentsErrorMessage(error, errors)),
    },
  });
}

export function useDocumentUpdate(employeeId: string) {
  const t = useTranslations("documents.toasts");
  const errors = useApiErrorTranslator("documents.errors");
  const queryClient = useQueryClient();
  return useUpdateDocument({
    mutation: {
      onSuccess: async () => {
        await invalidateDocuments(queryClient, employeeId);
        toast.success(t("updated"));
      },
      onError: (error) => toast.error(documentsErrorMessage(error, errors)),
    },
  });
}

export function useDocumentDelete(employeeId: string) {
  const t = useTranslations("documents.toasts");
  const errors = useApiErrorTranslator("documents.errors");
  const queryClient = useQueryClient();
  return useDeleteDocument({
    mutation: {
      onSuccess: async () => {
        await invalidateDocuments(queryClient, employeeId);
        toast.success(t("deleted"));
      },
      onError: (error) => toast.error(documentsErrorMessage(error, errors)),
    },
  });
}

export function useDocumentDownload(employeeId: string) {
  const errors = useApiErrorTranslator("documents.errors");

  return useCallback(
    async (documentId: string): Promise<void> => {
      try {
        const response = await downloadDocument(employeeId, documentId);
        if (response.status === 200) {
          window.open(response.data.url, "_blank", "noopener,noreferrer");
        }
      } catch (error) {
        toast.error(documentsErrorMessage(error, errors));
      }
    },
    [employeeId, errors],
  );
}
