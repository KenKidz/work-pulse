import type { Role } from "@workpulse/api-client/index.schemas";

export const EMPLOYEE_READ_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export const EMPLOYEE_MANAGE_ROLES: Role[] = ["hr", "admin", "super_admin"];
