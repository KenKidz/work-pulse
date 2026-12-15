import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useCreateLeaveRequest, useListLeaveTypes } from "@workpulse/api-client/leave";
import { toast } from "sonner";

import { LeaveRequestDialog } from "@/features/leave/components/LeaveRequestDialog";
import { formatDate, inclusiveDays } from "@/features/leave/dates";

import {
  apiError,
  listState,
  renderWithClient,
  wireMutation,
  wireQuery,
  type MutateFn,
} from "./helpers";

vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

vi.mock("@workpulse/api-client/employees", () => ({
  useGetCurrentEmployee: vi.fn(),
  useListEmployees: vi.fn(),
}));

vi.mock("@workpulse/api-client/leave", () => ({
  getListLeaveRequestsQueryKey: () => ["/api/v1/leave/requests"],
  getListLeaveBalancesQueryKey: () => ["/api/v1/leave/balances"],
  getListLeaveTypesQueryKey: () => ["/api/v1/leave/types"],
  useListLeaveRequests: vi.fn(),
  useListLeaveBalances: vi.fn(),
  useListLeaveTypes: vi.fn(),
  useCreateLeaveRequest: vi.fn(),
  useApproveLeaveRequest: vi.fn(),
  useRejectLeaveRequest: vi.fn(),
  useWithdrawLeaveRequest: vi.fn(),
}));

const ANNUAL = {
  id: "01900000-0000-7000-8000-00000000t001",
  code: "annual" as const,
  name: "RAW_DB_ANNUAL_NAME",
  counts_against_balance: true,
};

const UNPAID = {
  id: "01900000-0000-7000-8000-00000000t003",
  code: "unpaid" as const,
  name: "RAW_DB_UNPAID_NAME",
  counts_against_balance: false,
};

const createRequest = vi.fn<(variables: unknown) => Promise<unknown>>();

function renderDialog() {
  const onOpenChange = vi.fn();
  renderWithClient(<LeaveRequestDialog open onOpenChange={onOpenChange} />);
  return { onOpenChange };
}

async function fillForm(
  user: ReturnType<typeof userEvent.setup>,
  start = "2030-11-02",
  end = "2030-11-04",
) {
  await user.click(await screen.findByRole("combobox", { name: "Leave type" }));
  await user.click(await screen.findByRole("option", { name: "Unpaid leave" }));
  await user.type(screen.getByLabelText("Start date"), start);
  await user.type(screen.getByLabelText("End date"), end);
  await user.type(screen.getByLabelText("Reason (optional)"), "Family visit");
}

beforeEach(() => {
  vi.clearAllMocks();
  wireQuery(useListLeaveTypes, listState([ANNUAL, UNPAID]));
  wireMutation(useCreateLeaveRequest as unknown as MutateFn, createRequest);
});

describe("LeaveRequestDialog", () => {
  it("submits the pinned LeaveRequestCreate shape and closes", async () => {
    const user = userEvent.setup();
    createRequest.mockResolvedValue({ data: { status: 201 } });
    const { onOpenChange } = renderDialog();

    await fillForm(user);
    await user.click(screen.getByRole("button", { name: "Submit request" }));

    await waitFor(() =>
      expect(createRequest).toHaveBeenCalledWith({
        data: {
          leave_type_id: UNPAID.id,
          start_date: "2030-11-02",
          end_date: "2030-11-04",
          reason: "Family visit",
        },
      }),
    );
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(toast.success).toHaveBeenCalledWith("Request submitted");
  });

  it("renders a 409 overlap as a start-date error and keeps the dialog open", async () => {
    const user = userEvent.setup();
    createRequest.mockRejectedValue(
      apiError(409, "leave_overlaps", "Leave request overlaps an existing request"),
    );
    const { onOpenChange } = renderDialog();

    await fillForm(user);
    await user.click(screen.getByRole("button", { name: "Submit request" }));

    expect(
      await screen.findByText("This range overlaps a pending or approved leave request."),
    ).toBeInTheDocument();
    expect(toast.error).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("maps insufficient-balance, start-too-old, inactive and unknown server errors cleanly", async () => {
    const user = userEvent.setup();
    createRequest
      .mockRejectedValueOnce(
        apiError(409, "leave_insufficient_balance", "Leave request exceeds the remaining balance"),
      )
      .mockRejectedValueOnce(apiError(409, "leave_start_too_old", "Leave request start date is too old"))
      .mockRejectedValueOnce(apiError(409, "employee_not_active", "Employee is not active"))
      .mockRejectedValueOnce(apiError(500, "internal_error", "Raw backend detail"));
    renderDialog();

    await fillForm(user);
    const submitButton = screen.getByRole("button", { name: "Submit request" });

    await user.click(submitButton);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This request is longer than the remaining balance for that leave type.",
    );

    await user.click(submitButton);
    expect(
      await screen.findByText(
        "Annual and unpaid leave must start today or later; sick leave can start up to 7 days ago.",
      ),
    ).toBeInTheDocument();

    await user.click(submitButton);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This employee is not active, so leave can’t be requested.",
    );

    await user.click(submitButton);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Something went wrong. Please try again.",
    );
    expect(screen.queryByText("Raw backend detail")).not.toBeInTheDocument();
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("computes inclusive calendar days across DST transitions and guards invalid dates", () => {
    expect(inclusiveDays("2026-03-08", "2026-03-09")).toBe(2);
    expect(inclusiveDays("2026-11-01", "2026-11-02")).toBe(2);
    expect(inclusiveDays("2026-03-09", "2026-03-08")).toBeNull();
    expect(formatDate("not-a-date", "en-US")).toBe("not-a-date");
    expect(formatDate("2026-02-31", "en-US")).toBe("2026-02-31");
  });

  it("blocks an end date before the start date without calling the API", async () => {
    const user = userEvent.setup();
    renderDialog();

    await fillForm(user, "2030-11-04", "2030-11-02");
    await user.click(screen.getByRole("button", { name: "Submit request" }));

    expect(
      await screen.findByText("End date must be on or after the start date"),
    ).toBeInTheDocument();
    expect(createRequest).not.toHaveBeenCalled();
  });
});
