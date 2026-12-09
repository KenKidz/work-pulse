import { vi } from "vitest";

export function createDocumentsApiClientMock() {
  return {
    getListDocumentsQueryKey: (employeeId: string, params?: unknown) => [
      `/api/v1/employees/${employeeId}/documents`,
      ...(params ? [params] : []),
    ],
    useListDocuments: vi.fn(),
    downloadDocument: vi.fn(),
    useCreateDocumentUpload: vi.fn(),
    useCreateDocument: vi.fn(),
    useUpdateDocument: vi.fn(),
    useDeleteDocument: vi.fn(),
  };
}
