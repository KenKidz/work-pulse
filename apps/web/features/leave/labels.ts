import type { ComponentProps } from "react";

import type { Badge } from "@/components/ui/badge";
import type { Role } from "@workpulse/api-client/index.schemas";

import type { LeaveRequestStatus } from "./types";

type BadgeVariant = ComponentProps<typeof Badge>["variant"];

export const LEAVE_APPROVER_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export const leaveStatusVariant: Record<LeaveRequestStatus, BadgeVariant> = {
  pending: "warning",
  approved: "success",
  rejected: "destructive",
  withdrawn: "muted",
};
