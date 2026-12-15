import { dayjs } from "@/lib/datetime";

export function formatNotificationTime(iso: string, locale = "en-US"): string {
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dayjs.utc(iso).local().toDate());
}
