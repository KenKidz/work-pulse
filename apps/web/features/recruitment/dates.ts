import { dayjs } from "@/lib/datetime";

export function formatRecruitmentTimestamp(value: string, locale = "en-US"): string {
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function toLocalDateTimeInput(value: string): string {
  return dayjs(value).format("YYYY-MM-DDTHH:mm");
}

export function localDateTimeToUtc(value: string): string {
  return dayjs(value).utc().toISOString();
}

export function todayISO(): string {
  return dayjs.utc().format("YYYY-MM-DD");
}
