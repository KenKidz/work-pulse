import type { QueryClient } from "@tanstack/react-query";
import {
  getListCandidatesQueryKey,
  getListInterviewsQueryKey,
  getListJobsQueryKey,
} from "@workpulse/api-client/recruitment";

import { invalidateEmployees } from "@/features/employees/api";

export const recruitmentJobsQueryKey = [...getListJobsQueryKey()];
export const recruitmentCandidatesQueryKey = [...getListCandidatesQueryKey()];
export const recruitmentInterviewsQueryKey = [...getListInterviewsQueryKey()];

export function invalidateJobs(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: recruitmentJobsQueryKey });
}

export function invalidateCandidates(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: recruitmentCandidatesQueryKey });
}

export function invalidateInterviews(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: recruitmentInterviewsQueryKey });
}

export async function invalidateRecruitment(queryClient: QueryClient): Promise<void> {
  await Promise.all([
    invalidateJobs(queryClient),
    invalidateCandidates(queryClient),
    invalidateInterviews(queryClient),
  ]);
}

export async function invalidateRecruitmentHire(queryClient: QueryClient): Promise<void> {
  await Promise.all([invalidateRecruitment(queryClient), invalidateEmployees(queryClient)]);
}
