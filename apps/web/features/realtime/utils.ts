import { dayjs } from "@/lib/datetime";

import type { Employee, EmployeeSummary, PresenceRow, PresenceRowStatus } from "./types";

export type DirectoryEntry = { name: string; code: string };

export type EmployeeDirectory = Map<string, DirectoryEntry>;

const STATUS_ORDER: Record<PresenceRowStatus, number> = {
  present: 0,
  remote: 1,
  checked_out: 2,
  absent: 3,
  on_leave: 4,
};

export function buildEmployeeDirectory(
  items: EmployeeSummary[],
  me?: Employee | null,
): EmployeeDirectory {
  const directory: EmployeeDirectory = new Map();
  if (me != null) {
    directory.set(me.id, entryFor(me));
  }
  for (const employee of items) {
    directory.set(employee.id, entryFor(employee));
  }
  return directory;
}

function entryFor(
  employee: Pick<EmployeeSummary, "first_name" | "last_name" | "employee_code">,
): DirectoryEntry {
  return {
    name: `${employee.first_name} ${employee.last_name}`.trim(),
    code: employee.employee_code,
  };
}

export function employeeDisplayName(
  employeeId: string,
  directory: EmployeeDirectory,
  fallback = `Employee …${employeeId.slice(-4)}`,
): string {
  const name = directory.get(employeeId)?.name;
  return name !== undefined && name.length > 0 ? name : fallback;
}

export function employeeCode(employeeId: string, directory: EmployeeDirectory): string | null {
  return directory.get(employeeId)?.code ?? null;
}

export function sortPresenceRows(rows: PresenceRow[], directory: EmployeeDirectory): PresenceRow[] {
  return [...rows].sort((a, b) => {
    const byStatus = STATUS_ORDER[a.status] - STATUS_ORDER[b.status];
    if (byStatus !== 0) return byStatus;
    return employeeDisplayName(a.employee_id, directory).localeCompare(
      employeeDisplayName(b.employee_id, directory),
    );
  });
}

export function formatClockTime(iso: string, locale = "en-US"): string {
  return new Intl.DateTimeFormat(locale, {
    hour: "2-digit",
    minute: "2-digit",
  }).format(dayjs.utc(iso).toDate());
}

function withUnit(amount: number, unit: string): string {
  return unit.length > 1 ? `${amount} ${unit}` : `${amount}${unit}`;
}

export function formatMinutes(minutes: number, hourShort = "h", minuteShort = "m"): string {
  const safe = Math.max(0, minutes);
  const hours = Math.floor(safe / 60);
  const rest = safe % 60;
  if (hours === 0) return withUnit(rest, minuteShort);
  if (rest === 0) return withUnit(hours, hourShort);
  return `${withUnit(hours, hourShort)} ${withUnit(rest, minuteShort)}`;
}
