"use client";

import { useQuery } from "@tanstack/react-query";
import { listEmployees } from "@workpulse/api-client/employees";
import type { EmployeeSummary } from "@workpulse/api-client/index.schemas";

const PAGE_SIZE = 100;

export const employeeDirectoryQueryKey = ["employees", "directory", "all"] as const;

async function fetchAllEmployees(): Promise<EmployeeSummary[]> {
  const first = await listEmployees({ page: 1, page_size: PAGE_SIZE });
  if (first.status !== 200) return [];
  const totalPages = first.data.page.total_pages;
  if (totalPages <= 1) return first.data.items;

  const rest = await Promise.all(
    Array.from({ length: totalPages - 1 }, (_, index) =>
      listEmployees({ page: index + 2, page_size: PAGE_SIZE }),
    ),
  );
  return [first, ...rest].flatMap((response) =>
    response.status === 200 ? response.data.items : [],
  );
}

export function useEmployeeDirectory(enabled = true) {
  return useQuery({
    queryKey: employeeDirectoryQueryKey,
    queryFn: fetchAllEmployees,
    enabled,
    staleTime: 60_000,
  });
}
