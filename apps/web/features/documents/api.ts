import type { QueryClient } from "@tanstack/react-query";
import { getListDocumentsQueryKey } from "@workpulse/api-client/documents";

import type { DocumentUpload } from "./types";

export function documentsQueryKey(employeeId: string) {
  return getListDocumentsQueryKey(employeeId);
}

export function invalidateDocuments(queryClient: QueryClient, employeeId: string): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: documentsQueryKey(employeeId) });
}

export async function uploadStagedObject(
  upload: DocumentUpload,
  file: File,
  signal?: AbortSignal,
): Promise<void> {
  const body = new FormData();
  for (const [name, value] of Object.entries(upload.fields)) {
    body.append(name, value);
  }
  body.append("x-amz-meta-filename", encodeURIComponent(file.name));
  body.append("file", file);

  const response = await fetch(upload.url, { method: "POST", body, signal });
  if (!response.ok) {
    throw new Error(`Storage upload failed with status ${response.status}`);
  }
}
