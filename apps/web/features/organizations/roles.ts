/**
 * Web-side mirror of the Organizations domain's manage role set
 * (`apps/api/app/domains/organizations/policies.py`). The API remains the
 * authority; tables use this to hide write controls from read-only roles.
 */

import type { Role } from "@workpulse/api-client/index.schemas";

export const ORGANIZATION_MANAGE_ROLES: Role[] = ["hr", "admin", "super_admin"];
