import { dayjs } from "@/lib/datetime";

export function isCalendarDate(value: string): boolean {
  const parsed = dayjs.utc(value);
  return parsed.isValid() && parsed.format("YYYY-MM-DD") === value;
}

export function formatDocumentDate(value: string, locale = "en-US"): string {
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

export function formatDocumentTimestamp(value: string, locale = "en-US"): string {
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(value));
}

export function isExpiredDate(value: string | null | undefined, today = dayjs()): boolean {
  if (value === null || value === undefined || value === "") return false;
  return value < today.format("YYYY-MM-DD");
}
