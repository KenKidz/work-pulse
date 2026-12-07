/**
 * EmployeeDetailCard tests — RBAC gating (HR/Admin vs Manager), manager name
 * resolution & link gating, translated back link, error retry state, and
 * same-day EmploymentHistory ordering.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  useGetCurrentEmployee,
  useGetEmployee,
  useListDepartments,
  useListEmployees,
  useListLocations,
  useListPositions,
  useCreateEmployee,
  useUpdateEmployee,
  useTransferEmployee,
  useTerminateEmployee,
} from "@workpulse/api-client";

import { EmployeeDetailCard } from "@/features/employees/components/EmployeeDetailCard";
import { useEmployeeDirectory } from "@/features/employees/hooks/use-employee-directory";
import type { EmployeeDetail } from "@/features/employees/types";

import { listState, wireMutation, wireQuery } from "./helpers";

const authState = vi.hoisted(() => ({
  user: {
    id: "01900000-0000-7000-8000-0000000000b1",
    tenant_id: "01900000-0000-7000-8000-000000000001",
    email: "hr@workpulse.test",
    role: "hr" as string,
    employee_id: null as string | null,
    active: true,
    created_at: "2026-09-01T00:00:00Z",
    updated_at: "2026-09-01T00:00:00Z",
  },
}));

vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

vi.mock("@/features/auth/components/AuthGate", () => ({
  useAuth: () => ({ user: authState.user }),
}));

vi.mock("@/features/employees/hooks/use-employee-directory", () => ({
  employeeDirectoryQueryKey: ["employees", "directory", "all"],
  useEmployeeDirectory: vi.fn(),
}));

vi.mock("@workpulse/api-client", () => ({
  getListEmployeesQueryKey: () => ["/api/v1/employees"],
  getGetEmployeeQueryKey: (id: string) => [`/api/v1/employees/${id}`],
  getListEmploymentsQueryKey: (id: string) => [`/api/v1/employees/${id}/employments`],
  getListDepartmentsQueryKey: () => ["/api/v1/departments"],
  getListPositionsQueryKey: () => ["/api/v1/positions"],
  getListLocationsQueryKey: () => ["/api/v1/locations"],
  getGetCurrentEmployeeQueryKey: () => ["/api/v1/employees/me"],
  useListEmployees: vi.fn(),
  useGetCurrentEmployee: vi.fn(),
  useGetEmployee: vi.fn(),
  useCreateEmployee: vi.fn(),
  useUpdateEmployee: vi.fn(),
  useTransferEmployee: vi.fn(),
  useTerminateEmployee: vi.fn(),
  useListDepartments: vi.fn(),
  useListPositions: vi.fn(),
  useListLocations: vi.fn(),
}));

const DEPT_A = {
  id: "01900000-0000-7000-8000-000000000d01",
  tenant_id: "01900000-0000-7000-8000-000000000001",
  name: "Engineering",
  parent_department_id: null,
  archived_at: null,
  created_at: "2026-09-01T00:00:00Z",
  updated_at: "2026-09-01T00:00:00Z",
};
const DEPT_B = { ...DEPT_A, id: "01900000-0000-7000-8000-000000000d02", name: "People Ops" };
const POSITION = {
  id: "01900000-0000-7000-8000-000000000201",
  tenant_id: DEPT_A.tenant_id,
  title: "Software Engineer",
  description: null,
  archived_at: null,
  created_at: "2026-09-01T00:00:00Z",
  updated_at: "2026-09-01T00:00:00Z",
};
const LOCATION = {
  id: "01900000-0000-7000-8000-000000000301",
  tenant_id: DEPT_A.tenant_id,
  name: "Ho Chi Minh Office",
  address: null,
  timezone: "Asia/Ho_Chi_Minh",
  archived_at: null,
  created_at: "2026-09-01T00:00:00Z",
  updated_at: "2026-09-01T00:00:00Z",
};

const MANAGER_EMP = {
  id: "01900000-0000-7000-8000-00000000a023",
  tenant_id: DEPT_A.tenant_id,
  employee_code: "EMP-DEV02",
  first_name: "Morgan",
  last_name: "Manager",
  email: "manager@workpulse.test",
  phone: null,
  department_id: DEPT_A.id,
  position_id: POSITION.id,
  location_id: LOCATION.id,
  manager_id: null,
  employment_type: "full_time" as const,
  status: "active" as const,
  hired_at: "2026-01-05",
  terminated_at: null,
  created_at: "2026-01-05T00:00:00Z",
  updated_at: "2026-01-05T00:00:00Z",
};

const WORKER_DETAIL: EmployeeDetail = {
  id: "01900000-0000-7000-8000-00000000a021",
  tenant_id: DEPT_A.tenant_id,
  employee_code: "EMP-DEV01",
  first_name: "Wendy",
  last_name: "Worker",
  email: "worker@workpulse.test",
  phone: null,
  department_id: DEPT_B.id,
  position_id: POSITION.id,
  location_id: LOCATION.id,
  manager_id: MANAGER_EMP.id,
  employment_type: "full_time",
  status: "active",
  hired_at: "2026-01-05",
  terminated_at: null,
  created_at: "2026-01-05T00:00:00Z",
  updated_at: "2026-01-05T00:00:00Z",
  current_employment: {
    id: "01900000-0000-7000-8000-00000000e002",
    tenant_id: DEPT_A.tenant_id,
    employee_id: "01900000-0000-7000-8000-00000000a021",
    department_id: DEPT_B.id,
    position_id: POSITION.id,
    location_id: LOCATION.id,
    employment_type: "full_time",
    effective_from: "2026-01-05",
    effective_to: null,
    created_at: "2026-01-05T00:00:00Z",
  },
  employments: [
    // Intentionally place closed same-day period first to prove client sort puts open period first.
    {
      id: "01900000-0000-7000-8000-00000000e001",
      tenant_id: DEPT_A.tenant_id,
      employee_id: "01900000-0000-7000-8000-00000000a021",
      department_id: DEPT_A.id,
      position_id: POSITION.id,
      location_id: LOCATION.id,
      employment_type: "full_time",
      effective_from: "2026-01-05",
      effective_to: "2026-01-05",
      created_at: "2026-01-05T00:00:00Z",
    },
    {
      id: "01900000-0000-7000-8000-00000000e002",
      tenant_id: DEPT_A.tenant_id,
      employee_id: "01900000-0000-7000-8000-00000000a021",
      department_id: DEPT_B.id,
      position_id: POSITION.id,
      location_id: LOCATION.id,
      employment_type: "full_time",
      effective_from: "2026-01-05",
      effective_to: null,
      created_at: "2026-01-05T00:00:00Z",
    },
  ],
};

function renderCard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <EmployeeDetailCard id={WORKER_DETAIL.id} />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  authState.user = {
    ...authState.user,
    role: "hr",
    employee_id: null,
  };
  wireMutation(useCreateEmployee, vi.fn());
  wireMutation(useUpdateEmployee, vi.fn());
  wireMutation(useTransferEmployee, vi.fn());
  wireMutation(useTerminateEmployee, vi.fn());
  wireQuery(useListEmployees, listState([]));
  wireQuery(useListDepartments, listState([DEPT_A, DEPT_B]));
  wireQuery(useListPositions, listState([POSITION]));
  wireQuery(useListLocations, listState([LOCATION]));
  wireQuery(useEmployeeDirectory, {
    data: [MANAGER_EMP],
    isPending: false,
    isError: false,
    error: null,
    refetch: vi.fn(),
  });
  wireQuery(useGetCurrentEmployee, {
    data: undefined,
    isPending: false,
    isError: false,
    error: null,
    refetch: vi.fn(),
  });
  wireQuery(useGetEmployee, {
    data: { status: 200, data: WORKER_DETAIL },
    isPending: false,
    isError: false,
    error: null,
    refetch: vi.fn(),
  });
});

describe("EmployeeDetailCard", () => {
  it("shows management buttons and clickable manager link for HR, and orders same-day open period first", () => {
    renderCard();

    expect(screen.getByRole("link", { name: "Employees" })).toHaveAttribute("href", "/employees");
    expect(screen.getByRole("button", { name: "Edit profile" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Transfer employee" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Terminate employee" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Morgan Manager" })).toHaveAttribute(
      "href",
      `/employees/${MANAGER_EMP.id}`,
    );

    const periods = screen.getAllByTestId("employment-period");
    expect(periods).toHaveLength(2);
    expect(periods[0]).toHaveTextContent("People Ops");
    expect(periods[0]).toHaveTextContent("Current");
    expect(periods[1]).toHaveTextContent("Engineering");
  });

  it("hides management buttons and renders plain manager name from /me for a manager", () => {
    authState.user = {
      ...authState.user,
      role: "manager",
      employee_id: MANAGER_EMP.id,
    };
    // Manager's directory only contains direct reports, not the manager themself.
    wireQuery(useEmployeeDirectory, {
      data: [],
      isPending: false,
      isError: false,
      error: null,
      refetch: vi.fn(),
    });
    wireQuery(useGetCurrentEmployee, {
      data: { status: 200, data: MANAGER_EMP },
      isPending: false,
      isError: false,
      error: null,
      refetch: vi.fn(),
    });

    renderCard();

    expect(screen.queryByRole("button", { name: "Edit profile" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Transfer employee" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Terminate employee" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Morgan Manager" })).not.toBeInTheDocument();
    expect(screen.getByText("Morgan Manager")).toBeInTheDocument();
  });

  it("renders a retry button on load error", async () => {
    const refetch = vi.fn();
    wireQuery(useGetEmployee, {
      data: undefined,
      isPending: false,
      isError: true,
      error: new Error("network"),
      refetch,
    });
    const user = userEvent.setup();
    renderCard();

    expect(screen.getByRole("alert")).toHaveTextContent("Could not load this employee.");
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(refetch).toHaveBeenCalled();
  });
});
