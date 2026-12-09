import type { QueryClient } from "@tanstack/react-query";
import {
  getListEmployeeSkillsQueryKey,
  getListGoalsQueryKey,
  getListReviewFeedbackQueryKey,
  getListReviewsQueryKey,
  getListSkillsQueryKey,
} from "@workpulse/api-client/performance";

export const performanceGoalsQueryKey = [...getListGoalsQueryKey()];
export const performanceReviewsQueryKey = [...getListReviewsQueryKey()];
export const performanceSkillsQueryKey = [...getListSkillsQueryKey()];

export function invalidateGoals(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: performanceGoalsQueryKey });
}

export function invalidateReviews(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: performanceReviewsQueryKey });
}

export function invalidateSkills(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: performanceSkillsQueryKey });
}

export function invalidateEmployeeSkills(
  queryClient: QueryClient,
  employeeId: string,
): Promise<void> {
  return queryClient.invalidateQueries({
    queryKey: [...getListEmployeeSkillsQueryKey(employeeId)],
  });
}

export function invalidateAllEmployeeSkills(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({
    predicate: (query) => {
      const key = query.queryKey[0];
      return (
        typeof key === "string" &&
        key.startsWith("/api/v1/performance/employees/") &&
        key.endsWith("/skills")
      );
    },
  });
}

export function invalidateReviewFeedback(
  queryClient: QueryClient,
  reviewId: string,
): Promise<void> {
  return queryClient.invalidateQueries({
    queryKey: [...getListReviewFeedbackQueryKey(reviewId)],
  });
}
