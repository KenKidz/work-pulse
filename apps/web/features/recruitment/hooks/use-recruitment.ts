"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQueries, useQueryClient } from "@tanstack/react-query";
import { useListEmployees } from "@workpulse/api-client/employees";
import {
  getListDepartmentsQueryOptions,
  getListLocationsQueryOptions,
  getListPositionsQueryOptions,
  useListDepartments,
  useListLocations,
  useListPositions,
} from "@workpulse/api-client/organizations";
import {
  getListCandidatesQueryOptions,
  getListJobsQueryOptions,
  useAdvanceCandidate,
  useCancelInterview,
  useCloseJob,
  useCompleteInterview,
  useCreateCandidate,
  useCreateJob,
  useHireCandidate,
  useListCandidates,
  useListInterviews,
  useListJobs,
  useOpenJob,
  useRejectCandidate,
  useScheduleInterview,
  useUpdateCandidate,
  useUpdateInterview,
  useUpdateJob,
  useWithdrawCandidate,
} from "@workpulse/api-client/recruitment";
import { ApiError } from "@workpulse/api-client/mutator/custom-fetch";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { useAuth } from "@/features/auth/components/AuthGate";

import { useApiErrorTranslator } from "@/lib/api-errors";

import {
  invalidateInterviews,
  invalidateJobs,
  invalidateRecruitment,
  invalidateRecruitmentHire,
} from "../api";
import { recruitmentErrorMessage } from "../labels";
import { RECRUITMENT_MANAGER_ROLES, RECRUITMENT_NAV_ROLES } from "../roles";
import type {
  Candidate,
  Department,
  EmployeeSummary,
  Job,
  ListCandidatesParams,
  ListInterviewsParams,
  ListJobsParams,
  Location,
  Position,
} from "../types";

export function useRecruitmentAccess() {
  const { user } = useAuth();
  const router = useRouter();
  const canView = RECRUITMENT_NAV_ROLES.includes(user.role);
  const canManage = RECRUITMENT_MANAGER_ROLES.includes(user.role);

  useEffect(() => {
    if (!canView) {
      router.replace("/dashboard");
    }
  }, [canView, router]);

  return { user, canView, canManage };
}

const DIRECTORY_PAGE_SIZE = 100;
const DIRECTORY_MAX_PAGES = 20;

type DirectoryPage = {
  items: unknown[];
  totalPages: number;
};

function readDirectoryPage(data: unknown): DirectoryPage | null {
  if (typeof data !== "object" || data === null) return null;
  const response = data as {
    status?: unknown;
    data?: { items?: unknown; page?: { total_pages?: unknown } };
  };
  if (response.status !== 200 || !Array.isArray(response.data?.items)) return null;
  const totalPages = response.data?.page?.total_pages;
  return {
    items: response.data.items,
    totalPages: typeof totalPages === "number" ? totalPages : 1,
  };
}

function directoryPageNumbers(data: unknown): number[] {
  const totalPages = readDirectoryPage(data)?.totalPages ?? 1;
  const capped = Math.min(Math.max(totalPages, 1), DIRECTORY_MAX_PAGES);
  return Array.from({ length: capped - 1 }, (_, index) => index + 2);
}

function directoryItems<T>(pages: readonly unknown[]): T[] {
  return pages.flatMap((page) => {
    const parsed = readDirectoryPage(page);
    return parsed === null ? [] : (parsed.items as T[]);
  });
}

export function useRecruitmentDirectory() {
  const departmentsFirst = useListDepartments({
    include_archived: true,
    page_size: DIRECTORY_PAGE_SIZE,
    page: 1,
  });
  const positionsFirst = useListPositions({
    include_archived: true,
    page_size: DIRECTORY_PAGE_SIZE,
    page: 1,
  });
  const locationsFirst = useListLocations({
    include_archived: true,
    page_size: DIRECTORY_PAGE_SIZE,
    page: 1,
  });

  const departmentsRest = useQueries({
    queries: directoryPageNumbers(departmentsFirst.data).map((page) =>
      getListDepartmentsQueryOptions({
        include_archived: true,
        page_size: DIRECTORY_PAGE_SIZE,
        page,
      }),
    ),
  });
  const positionsRest = useQueries({
    queries: directoryPageNumbers(positionsFirst.data).map((page) =>
      getListPositionsQueryOptions({
        include_archived: true,
        page_size: DIRECTORY_PAGE_SIZE,
        page,
      }),
    ),
  });
  const locationsRest = useQueries({
    queries: directoryPageNumbers(locationsFirst.data).map((page) =>
      getListLocationsQueryOptions({
        include_archived: true,
        page_size: DIRECTORY_PAGE_SIZE,
        page,
      }),
    ),
  });

  const departments = directoryItems<Department>([
    departmentsFirst.data,
    ...departmentsRest.map((query) => query.data),
  ]);
  const positions = directoryItems<Position>([
    positionsFirst.data,
    ...positionsRest.map((query) => query.data),
  ]);
  const locations = directoryItems<Location>([
    locationsFirst.data,
    ...locationsRest.map((query) => query.data),
  ]);

  return {
    departments,
    positions,
    locations,
    departmentNames: new Map(departments.map((row) => [row.id, row.name])),
    positionNames: new Map(positions.map((row) => [row.id, row.title])),
    locationNames: new Map(locations.map((row) => [row.id, row.name])),
  };
}

export function useRecruitmentJobDirectory() {
  const first = useListJobs({ page: 1, page_size: DIRECTORY_PAGE_SIZE });
  const rest = useQueries({
    queries: directoryPageNumbers(first.data).map((page) =>
      getListJobsQueryOptions({ page, page_size: DIRECTORY_PAGE_SIZE }),
    ),
  });

  const jobs = directoryItems<Job>([first.data, ...rest.map((query) => query.data)]);

  return {
    jobs,
    openJobs: jobs.filter((job) => job.status === "open"),
    jobNames: new Map(jobs.map((job) => [job.id, job.title])),
    isPending: first.isPending,
  };
}

export function useJobs(params?: ListJobsParams) {
  return useListJobs(params);
}

export function useCandidates(params?: ListCandidatesParams) {
  return useListCandidates(params);
}

export function useInterviews(params?: ListInterviewsParams) {
  return useListInterviews(params);
}

export function useRecruitmentCandidateDirectory() {
  const first = useListCandidates({ page: 1, page_size: DIRECTORY_PAGE_SIZE });
  const rest = useQueries({
    queries: directoryPageNumbers(first.data).map((page) =>
      getListCandidatesQueryOptions({ page, page_size: DIRECTORY_PAGE_SIZE }),
    ),
  });

  const candidates = directoryItems<Candidate>([first.data, ...rest.map((query) => query.data)]);

  return {
    interviewingCandidates: candidates.filter((row) => row.status === "interviewing"),
    candidateNames: new Map(
      candidates.map((row) => [row.id, `${row.first_name} ${row.last_name}`]),
    ),
    isPending: first.isPending,
  };
}

export function useActiveEmployees(): EmployeeSummary[] {
  const query = useListEmployees({ status: "active", page_size: 100 });
  return query.data?.status === 200 ? query.data.data.items : [];
}

export type JobFieldName =
  "title" | "description" | "department_id" | "position_id" | "location_id" | "openings" | "root";

export type JobFieldErrors = Partial<Record<JobFieldName, string>>;

export function jobFieldErrors(
  error: unknown,
  t: (
    key: Parameters<typeof recruitmentErrorMessage>[1] extends (key: infer K) => string ? K : never,
  ) => string,
): JobFieldErrors {
  const message = recruitmentErrorMessage(error, t);
  if (error instanceof ApiError) {
    switch (error.code) {
      case "department_not_found":
        return { department_id: message };
      case "position_not_found":
        return { position_id: message };
      case "location_not_found":
        return { location_id: message };
      default:
        return { root: message };
    }
  }
  return { root: message };
}

export function useJobCreate() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useCreateJob({
    mutation: {
      onSuccess: async () => {
        await invalidateJobs(queryClient);
        toast.success(t("jobCreated"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useJobUpdate() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useUpdateJob({
    mutation: {
      onSuccess: async () => {
        await invalidateJobs(queryClient);
        toast.success(t("jobUpdated"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useJobOpen() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useOpenJob({
    mutation: {
      onSuccess: async () => {
        await invalidateJobs(queryClient);
        toast.success(t("jobOpened"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useJobClose() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useCloseJob({
    mutation: {
      onSuccess: async () => {
        await invalidateJobs(queryClient);
        toast.success(t("jobClosed"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export type CandidateFieldName =
  "job_id" | "first_name" | "last_name" | "email" | "phone" | "source" | "notes" | "root";

export type CandidateFieldErrors = Partial<Record<CandidateFieldName, string>>;

export function candidateFieldErrors(
  error: unknown,
  t: Parameters<typeof recruitmentErrorMessage>[1],
): CandidateFieldErrors {
  const message = recruitmentErrorMessage(error, t);
  if (error instanceof ApiError) {
    switch (error.code) {
      case "candidate_already_applied":
        return { email: message };
      case "job_not_open":
      case "job_not_found":
        return { job_id: message };
      default:
        return { root: message };
    }
  }
  return { root: message };
}

export type HireFieldName =
  | "employment_type"
  | "hired_at"
  | "manager_id"
  | "employee_code"
  | "first_name"
  | "last_name"
  | "email"
  | "phone"
  | "root";

export type HireFieldErrors = Partial<Record<HireFieldName, string>>;

export function hireFieldErrors(
  error: unknown,
  t: Parameters<typeof recruitmentErrorMessage>[1],
): HireFieldErrors {
  const message = recruitmentErrorMessage(error, t);
  if (error instanceof ApiError) {
    switch (error.code) {
      case "employee_email_taken":
        return { email: message };
      case "employee_code_taken":
        return { employee_code: message };
      case "employee_manager_invalid":
        return { manager_id: message };
      case "validation_error":
        return { hired_at: message };
      default:
        return { root: message };
    }
  }
  return { root: message };
}

export function useCandidateCreate() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useCreateCandidate({
    mutation: {
      onSuccess: async () => {
        await invalidateRecruitment(queryClient);
        toast.success(t("candidateAdded"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useCandidateUpdate() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useUpdateCandidate({
    mutation: {
      onSuccess: async () => {
        await invalidateRecruitment(queryClient);
        toast.success(t("candidateUpdated"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useCandidateAdvance() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useAdvanceCandidate({
    mutation: {
      onSuccess: async () => {
        await invalidateRecruitment(queryClient);
        toast.success(t("candidateAdvanced"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useCandidateReject() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useRejectCandidate({
    mutation: {
      onSuccess: async () => {
        await invalidateRecruitment(queryClient);
        toast.success(t("candidateRejected"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useCandidateWithdraw() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useWithdrawCandidate({
    mutation: {
      onSuccess: async () => {
        await invalidateRecruitment(queryClient);
        toast.success(t("candidateWithdrawn"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useCandidateHire() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useHireCandidate({
    mutation: {
      onSuccess: async () => {
        await invalidateRecruitmentHire(queryClient);
        toast.success(t("candidateHired"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export type InterviewFieldName =
  "candidate_id" | "interviewer_id" | "scheduled_at" | "notes" | "rating" | "root";

export type InterviewFieldErrors = Partial<Record<InterviewFieldName, string>>;

export function interviewFieldErrors(
  error: unknown,
  t: Parameters<typeof recruitmentErrorMessage>[1],
): InterviewFieldErrors {
  const message = recruitmentErrorMessage(error, t);
  if (error instanceof ApiError) {
    switch (error.code) {
      case "interviewer_not_found":
      case "interviewer_not_active":
        return { interviewer_id: message };
      case "candidate_stage_conflict":
      case "candidate_not_found":
        return { candidate_id: message };
      default:
        return { root: message };
    }
  }
  return { root: message };
}

export function useInterviewSchedule() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useScheduleInterview({
    mutation: {
      onSuccess: async () => {
        await invalidateInterviews(queryClient);
        toast.success(t("interviewScheduled"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useInterviewUpdate() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useUpdateInterview({
    mutation: {
      onSuccess: async () => {
        await invalidateInterviews(queryClient);
        toast.success(t("interviewUpdated"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useInterviewComplete() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useCompleteInterview({
    mutation: {
      onSuccess: async () => {
        await invalidateInterviews(queryClient);
        toast.success(t("feedbackSubmitted"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}

export function useInterviewCancel() {
  const t = useTranslations("recruitment.toasts");
  const errors = useApiErrorTranslator("recruitment.errors");
  const queryClient = useQueryClient();
  return useCancelInterview({
    mutation: {
      onSuccess: async () => {
        await invalidateInterviews(queryClient);
        toast.success(t("interviewCancelled"));
      },
      onError: (error) => toast.error(recruitmentErrorMessage(error, errors)),
    },
  });
}
