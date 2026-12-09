import dayjs from "dayjs";
import utc from "dayjs/plugin/utc";
import timezone from "dayjs/plugin/timezone";

dayjs.extend(utc);
dayjs.extend(timezone);

export { dayjs };

export function formatDateTime(iso: string, timeZone: string, format = "YYYY-MM-DD HH:mm"): string {
  return dayjs.utc(iso).tz(timeZone).format(format);
}
