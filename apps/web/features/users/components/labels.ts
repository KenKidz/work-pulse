import type { Role } from "../types";

export const ALL_ROLES: Role[] = ["employee", "manager", "hr", "finance", "admin", "super_admin"];

export function accountStatusVariant(active: boolean): "success" | "muted" {
  return active ? "success" : "muted";
}
