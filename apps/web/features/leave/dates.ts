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
  const parsed = dayjs.utc(dateOnly ? `${value}T00:00:00Z` : value);
  if (!parsed.isValid() || (dateOnly && parsed.format("YYYY-MM-DD") !== value)) return value;
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
    ...(dateOnly ? { timeZone: "UTC" } : {}),
  }).format(parsed.toDate());
}

export function inclusiveDays(start: string, end: string): number | null {
  if (!start || !end || end < start) return null;
  const startDay = dayjs.utc(`${start}T00:00:00Z`);
  const endDay = dayjs.utc(`${end}T00:00:00Z`);
  if (!startDay.isValid() || !endDay.isValid()) return null;
  return endDay.diff(startDay, "day") + 1;
}
