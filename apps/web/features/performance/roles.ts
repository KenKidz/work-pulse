import type { Role } from "@workpulse/api-client/index.schemas";

export const PERFORMANCE_NAV_ROLES: Role[] = [
  "employee",
  "manager",
  "hr",
  "finance",
  "admin",
  "super_admin",
];

export const GOAL_MANAGE_ROLES: Role[] = ["employee", "manager", "hr", "admin", "super_admin"];

export const REVIEW_AUTHOR_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export const SKILL_CATALOG_ROLES: Role[] = ["hr", "admin", "super_admin"];

export const EMPLOYEE_SKILL_ROLES: Role[] = ["employee", "manager", "hr", "admin", "super_admin"];

export const FEEDBACK_NOMINATE_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export const PERFORMANCE_TEAM_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export const PERFORMANCE_TENANT_ROLES: Role[] = ["hr", "admin", "super_admin"];
