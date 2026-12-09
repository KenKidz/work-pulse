import type { QueryClient } from "@tanstack/react-query";
import {
  getListDepartmentsQueryKey,
  getListLocationsQueryKey,
  getListPositionsQueryKey,
} from "@workpulse/api-client/organizations";

export const departmentsQueryKey = [...getListDepartmentsQueryKey()];
export const positionsQueryKey = [...getListPositionsQueryKey()];
export const locationsQueryKey = [...getListLocationsQueryKey()];

export function invalidateDepartments(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: departmentsQueryKey });
}

export function invalidatePositions(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: positionsQueryKey });
}

export function invalidateLocations(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: locationsQueryKey });
}
