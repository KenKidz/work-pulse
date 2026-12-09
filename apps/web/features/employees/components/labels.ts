import type { EmployeeStatus } from "../types";

export const statusVariant: Record<EmployeeStatus, "success" | "warning" | "muted"> = {
  active: "success",
  on_leave: "warning",
  terminated: "muted",
};
