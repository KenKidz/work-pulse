import { dayjs } from "@/lib/datetime";

export function todayISO(): string {
  return dayjs().format("YYYY-MM-DD");
}

export function formatDate(value: string, locale = "en-US"): string {
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
    ...(dateOnly ? { timeZone: "UTC" } : {}),
  }).format(dayjs.utc(value).toDate());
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

export function formatDuration(minutes: number, hourShort = "h", minuteShort = "m"): string {
  const safe = Math.max(0, minutes);
  const hours = Math.floor(safe / 60);
  const rest = safe % 60;
  if (hours === 0) return withUnit(rest, minuteShort);
  if (rest === 0) return withUnit(hours, hourShort);
  return `${withUnit(hours, hourShort)} ${withUnit(rest, minuteShort)}`;
}
