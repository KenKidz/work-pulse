import type { Role } from "@workpulse/api-client/index.schemas";

export const DOCUMENT_MANAGE_ROLES: Role[] = ["hr", "admin", "super_admin"];

export function canManageDocuments(role: Role): boolean {
  return DOCUMENT_MANAGE_ROLES.includes(role);
}
