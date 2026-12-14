"use client";

import { Activity } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { cn } from "cn";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/empty-state";

import type { RealtimeActivityEntry, RealtimeActivityEntryAction } from "../types";
import type { EmployeeDirectory } from "../utils";
import { employeeDisplayName, formatClockTime } from "../utils";

function activityActionLabel(
  action: RealtimeActivityEntryAction,
  t: ReturnType<typeof useTranslations<"realtime">>,
): string {
  return action === "checked_in" ? t("activity.checked_in") : t("activity.checked_out");
}

export function LiveActivityRail({
  activity,
  directory,
}: {
  activity: RealtimeActivityEntry[];
  directory: EmployeeDirectory;
}) {
  const t = useTranslations("realtime");
  const locale = useLocale();
  const latest = activity.at(0);
  return (
    <Card data-testid="live-activity" className="gap-0 rounded-md border-border py-0 shadow-none">
      <CardHeader className="px-5 pt-5 pb-4">
        <CardTitle>{t("activityRail.title")}</CardTitle>
        <CardDescription>{t("activityRail.description")}</CardDescription>
      </CardHeader>
      <CardContent className="px-5 pb-5">
        <p
          role="status"
          aria-atomic="true"
          data-testid="live-activity-announcer"
          className="sr-only"
        >
          {latest === undefined
            ? ""
            : t("activityRail.announcer", {
                name: employeeDisplayName(
                  latest.employee_id,
                  directory,
                  t("employeeFallback", { id: latest.employee_id.slice(-4) }),
                ),
                action: activityActionLabel(latest.action, t),
                time: formatClockTime(latest.occurred_at, locale),
              })}
        </p>
        {activity.length === 0 ? (
          <EmptyState icon={Activity} message={t("activityRail.empty")} />
        ) : (
          <div
            role="region"
            aria-label={t("activityRail.regionLabel")}
            tabIndex={0}
            data-testid="live-activity-scroll"
            className="max-h-[min(55dvh,32rem)] overflow-y-auto focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            <ol
              aria-label={t("activityRail.listLabel")}
              className="relative flex flex-col gap-1 before:absolute before:inset-y-4 before:left-[5.25rem] before:w-px before:bg-border before:content-['']"
            >
              {activity.map((entry) => {
                const checkedIn = entry.action === "checked_in";
                return (
                  <li
                    key={`${entry.employee_id}-${entry.action}-${entry.occurred_at}`}
                    className="grid grid-cols-[4rem_1rem_minmax(0,1fr)] items-center gap-x-3 py-2"
                  >
                    <time
                      dateTime={entry.occurred_at}
                      className="text-right font-mono text-xs whitespace-nowrap text-muted-foreground tabular-nums"
                    >
                      {formatClockTime(entry.occurred_at, locale)}
                    </time>
                    <span
                      aria-hidden="true"
                      className="relative z-10 mx-auto flex size-3 items-center justify-center rounded-full bg-card"
                    >
                      <span
                        className={cn(
                          "size-2 rounded-full",
                          checkedIn ? "bg-success" : "bg-primary",
                        )}
                      />
                    </span>
                    <span className="min-w-0 text-sm break-words">
                      <span className="font-medium">
                        {employeeDisplayName(
                          entry.employee_id,
                          directory,
                          t("employeeFallback", { id: entry.employee_id.slice(-4) }),
                        )}
                      </span>{" "}
                      <span className={cn(checkedIn ? "text-success" : "text-muted-foreground")}>
                        {activityActionLabel(entry.action, t)}
                      </span>
                    </span>
                  </li>
                );
              })}
            </ol>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
