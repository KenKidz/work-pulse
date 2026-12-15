import { dayjs } from "@/lib/datetime";

export function todayISO(): string {
  return dayjs.utc().format("YYYY-MM-DD");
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

const hoursFormatters = new Map<string, Intl.NumberFormat>();

export function formatHours(value: number, locale = "en-US"): string {
  const cached = hoursFormatters.get(locale);
  if (cached !== undefined) return cached.format(Number(value));
  const formatter = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
  hoursFormatters.set(locale, formatter);
  return formatter.format(Number(value));
}
