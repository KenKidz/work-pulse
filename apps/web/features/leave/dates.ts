import { dayjs } from "@/lib/datetime";

import type { LeaveTypeCode } from "./types";

export function todayISO(): string {
  return dayjs.utc().format("YYYY-MM-DD");
}

export function earliestStartDate(code: LeaveTypeCode | undefined): string {
  return code === "sick" ? dayjs.utc().subtract(7, "day").format("YYYY-MM-DD") : todayISO();
}

export function formatDate(value: string, locale = "en-US"): string {
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
    ...(dateOnly ? { timeZone: "UTC" } : {}),
  }).format(new Date(dateOnly ? `${value}T00:00:00Z` : value));
}

export function inclusiveDays(start: string, end: string): number | null {
  if (!start || !end || end < start) return null;
  return dayjs(end).diff(dayjs(start), "day") + 1;
}
