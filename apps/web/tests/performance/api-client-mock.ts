import { vi } from "vitest";

export function createPerformanceApiClientMock() {
  return {
    getListGoalsQueryKey: () => ["/api/v1/performance/goals"],
    getListReviewsQueryKey: () => ["/api/v1/performance/reviews"],
    getListSkillsQueryKey: () => ["/api/v1/performance/skills"],
    getListEmployeeSkillsQueryKey: (employeeId: string) => [
      `/api/v1/performance/employees/${employeeId}/skills`,
    ],
    getListReviewFeedbackQueryKey: (reviewId: string) => [
      "/api/v1/performance/reviews",
      reviewId,
      "feedback",
    ],
    useListGoals: vi.fn(),
    useListReviews: vi.fn(),
    useListSkills: vi.fn(),
    useListEmployeeSkills: vi.fn(),
    useListReviewFeedback: vi.fn(),
    useCreateGoal: vi.fn(),
    useUpdateGoal: vi.fn(),
    useActivateGoal: vi.fn(),
    useCompleteGoal: vi.fn(),
    useCancelGoal: vi.fn(),
    useCreateReview: vi.fn(),
    useUpdateReview: vi.fn(),
    useCompleteReview: vi.fn(),
    useCancelReview: vi.fn(),
    useSubmitReviewFeedback: vi.fn(),
    useCreateSkill: vi.fn(),
    useUpdateSkill: vi.fn(),
    useArchiveSkill: vi.fn(),
    useRestoreSkill: vi.fn(),
    useRecordEmployeeSkill: vi.fn(),
    useUpdateEmployeeSkill: vi.fn(),
    useRemoveEmployeeSkill: vi.fn(),
  };
}
