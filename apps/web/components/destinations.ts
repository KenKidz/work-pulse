import {
  Banknote,
  BriefcaseBusiness,
  Building2,
  CalendarClock,
  CalendarDays,
  ChartColumn,
  IdCard,
  LayoutDashboard,
  MonitorDot,
  ReceiptText,
  Target,
  Timer,
  UserCog,
  Users,
  type LucideIcon,
} from "lucide-react";

import type { Role } from "@workpulse/api-client/index.schemas";

import { EMPLOYEE_READ_ROLES } from "@/features/employees/roles";
import { PERFORMANCE_NAV_ROLES } from "@/features/performance/roles";
import { PAYROLL_VIEW_ROLES } from "@/features/payroll/roles";
import { RECRUITMENT_NAV_ROLES } from "@/features/recruitment/roles";
import { REPORT_READ_ROLES } from "@/features/reports/roles";

export type DestinationKey = "employees" | "attendance" | "organization";

export type Destination = {
  href: string;
  key: DestinationKey;
  icon: LucideIcon;
  roles?: Role[];
};

export const DESTINATIONS: Destination[] = [
  { href: "/employees", key: "employees", icon: Users, roles: EMPLOYEE_READ_ROLES },
  { href: "/attendance", key: "attendance", icon: CalendarClock },
  { href: "/settings/organization", key: "organization", icon: Building2 },
];

export type NavKey =
  | "dashboard"
  | DestinationKey
  | "leave"
  | "overtime"
  | "payroll"
  | "myPayslips"
  | "myDocuments"
  | "reports"
  | "recruitment"
  | "performance"
  | "commandCenter"
  | "users";

export type NavItem = {
  href: string;
  key: NavKey;
  icon: LucideIcon;
  roles?: Role[];
};

export const MANAGE_USER_ROLES: Role[] = ["admin", "super_admin"];

export const COMMAND_CENTER_ROLES: Role[] = ["manager", "hr", "admin", "super_admin"];

export function activeNavHref(pathname: string, items: NavItem[]): string | null {
  let active: string | null = null;
  for (const item of items) {
    const matches = pathname === item.href || pathname.startsWith(`${item.href}/`);
    if (matches && (active === null || item.href.length > active.length)) {
      active = item.href;
    }
  }
  return active;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", key: "dashboard", icon: LayoutDashboard },
  ...DESTINATIONS.map(({ href, key, icon, roles }) => ({ href, key, icon, roles })),
  { href: "/leave", key: "leave", icon: CalendarDays },
  { href: "/overtime", key: "overtime", icon: Timer },
  {
    href: "/payroll",
    key: "payroll",
    icon: Banknote,
    roles: PAYROLL_VIEW_ROLES,
  },
  { href: "/payroll/my-payslips", key: "myPayslips", icon: ReceiptText },
  { href: "/profile", key: "myDocuments", icon: IdCard },
  {
    href: "/reports",
    key: "reports",
    icon: ChartColumn,
    roles: REPORT_READ_ROLES,
  },
  {
    href: "/recruitment",
    key: "recruitment",
    icon: BriefcaseBusiness,
    roles: RECRUITMENT_NAV_ROLES,
  },
  {
    href: "/performance",
    key: "performance",
    icon: Target,
    roles: PERFORMANCE_NAV_ROLES,
  },
  {
    href: "/command-center",
    key: "commandCenter",
    icon: MonitorDot,
    roles: COMMAND_CENTER_ROLES,
  },
  {
    href: "/settings/users",
    key: "users",
    icon: UserCog,
    roles: MANAGE_USER_ROLES,
  },
];

export type NavGroupKey =
  "overview" | "workforce" | "payroll" | "hiring" | "insight" | "administration";

export type NavGroup = {
  key: NavGroupKey;
  items: NavItem[];
};

const NAV_GROUP_DEFINITIONS: { key: NavGroupKey; itemKeys: NavKey[] }[] = [
  { key: "overview", itemKeys: ["dashboard"] },
  {
    key: "workforce",
    itemKeys: ["employees", "attendance", "leave", "overtime", "performance"],
  },
  { key: "payroll", itemKeys: ["payroll", "myPayslips"] },
  { key: "hiring", itemKeys: ["recruitment"] },
  { key: "insight", itemKeys: ["reports", "commandCenter"] },
  {
    key: "administration",
    itemKeys: ["users", "organization", "myDocuments"],
  },
];

export const NAV_GROUPS: NavGroup[] = NAV_GROUP_DEFINITIONS.map(({ key, itemKeys }) => ({
  key,
  items: itemKeys.flatMap((itemKey) => {
    const item = NAV_ITEMS.find((candidate) => candidate.key === itemKey);
    return item ? [item] : [];
  }),
}));

export function visibleNavGroups(role: Role | null): NavGroup[] {
  return NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter(
      (item) => !item.roles || (role !== null && item.roles.includes(role)),
    ),
  })).filter((group) => group.items.length > 0);
}
