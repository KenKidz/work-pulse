"use client";

import { CircleAlert } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { dayjs } from "@/lib/datetime";

import type { PresenceSocketStatus } from "../hooks/use-presence-socket";
import { formatClockTime } from "../utils";

type LiveStatusBannerProps = {
  status: PresenceSocketStatus;
  updatedAt: number;
};

export function LiveStatusBanner({ status, updatedAt }: LiveStatusBannerProps) {
  const t = useTranslations("realtime.live");
  const locale = useLocale();

  if (status === "live") {
    return (
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-success/25 bg-success/5 px-4 py-2.5 text-sm">
        <span
          role="status"
          data-testid="live-status"
          className="flex items-center gap-2 font-medium text-success"
        >
          <span aria-hidden="true" className="relative flex size-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-success opacity-60 motion-reduce:hidden" />
            <span className="relative inline-flex size-2.5 rounded-full bg-success" />
          </span>
          {t("label")}
        </span>
        <span className="text-muted-foreground">{t("description")}</span>
        {updatedAt > 0 ? (
          <span className="ml-auto font-mono text-xs text-muted-foreground tabular-nums">
            {t("updated", { time: formatClockTime(dayjs(updatedAt).toISOString(), locale) })}
          </span>
        ) : null}
      </div>
    );
  }

  if (status === "connecting") {
    return (
      <Alert role="status">
        <Spinner />
        <AlertTitle>{t("connectingTitle")}</AlertTitle>
        <AlertDescription>{t("connectingDescription")}</AlertDescription>
      </Alert>
    );
  }

  return (
    <Alert variant="destructive" role="status">
      <CircleAlert aria-hidden="true" />
      <AlertTitle>{t("unavailableTitle")}</AlertTitle>
      <AlertDescription>
        <p>{t("unavailableDescription")}</p>
      </AlertDescription>
    </Alert>
  );
}
