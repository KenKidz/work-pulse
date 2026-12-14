"use client";

import { CircleAlert } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect, useMemo } from "react";

import { useGetCurrentEmployee } from "@workpulse/api-client/employees";

import { BoardCountsPlaceholder } from "@/components/board-counts";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { COMMAND_CENTER_ROLES } from "@/components/destinations";
import { useAuth } from "@/features/auth/components/AuthGate";
import { useEmployeeDirectory } from "@/features/employees/hooks/use-employee-directory";
import { sharedApiErrorMessage, type SharedApiErrorTranslator } from "@/lib/api-errors";

import type { SocketFactory } from "../hooks/use-presence-socket";
import { usePresenceSocket } from "../hooks/use-presence-socket";
import { isForbiddenError, useRealtimeBoard } from "../hooks/use-realtime-board";
import { buildEmployeeDirectory, sortPresenceRows } from "../utils";
import { LiveActivityRail } from "./LiveActivityRail";
import { LiveCounts } from "./LiveCounts";
import { LiveStatusBanner } from "./LiveStatusBanner";
import { PresenceTable } from "./PresenceTable";

function BoardLoadingPlaceholder() {
  const t = useTranslations("realtime");
  return (
    <div className="flex flex-col gap-6">
      <BoardCountsPlaceholder />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(17rem,0.8fr)]">
        <Card className="gap-0 rounded-md border-border py-0 shadow-none">
          <CardHeader className="px-5 pt-5 pb-4">
            <CardTitle>{t("presence.title")}</CardTitle>
            <CardDescription>{t("presence.description")}</CardDescription>
          </CardHeader>
          <CardContent className="px-5 pb-5">
            <div
              role="status"
              className="flex min-h-[min(45dvh,24rem)] items-center justify-center gap-2 text-sm text-muted-foreground"
            >
              <Spinner className="size-4" />
              <p>{t("commandCenter.loading")}</p>
            </div>
          </CardContent>
        </Card>
        <Card className="gap-0 rounded-md border-border py-0 shadow-none">
          <CardHeader className="px-5 pt-5 pb-4">
            <CardTitle>{t("activityRail.title")}</CardTitle>
            <CardDescription>{t("activityRail.description")}</CardDescription>
          </CardHeader>
          <CardContent className="px-5 pb-5">
            <div className="min-h-[min(45dvh,24rem)]" aria-hidden="true" />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function CommandCenter({ socketFactory }: { socketFactory?: SocketFactory } = {}) {
  const t = useTranslations("realtime.commandCenter");
  const common = useTranslations("common.actions");
  const commonErrors = useTranslations("common.errors") as SharedApiErrorTranslator;
  const router = useRouter();
  const { user } = useAuth();
  const allowed = COMMAND_CENTER_ROLES.includes(user.role);

  useEffect(() => {
    if (!allowed) {
      router.replace("/dashboard");
    }
  }, [allowed, router]);

  const boardQuery = useRealtimeBoard(allowed);
  const denied = boardQuery.isError && isForbiddenError(boardQuery.error);
  const employeesQuery = useEmployeeDirectory(allowed && !denied);
  const meQuery = useGetCurrentEmployee({
    query: { enabled: allowed && !denied && user.employee_id !== null },
  });
  const { status } = usePresenceSocket({ enabled: allowed && !denied, socketFactory });

  const employees = employeesQuery.data;
  const meResponse = meQuery.data;
  const directory = useMemo(
    () =>
      buildEmployeeDirectory(
        employees ?? [],
        meResponse && meResponse.status === 200 ? meResponse.data : null,
      ),
    [employees, meResponse],
  );

  const response = boardQuery.data;
  const board = response && response.status === 200 ? response.data : null;
  const rows = useMemo(
    () => sortPresenceRows(board?.presence ?? [], directory),
    [board?.presence, directory],
  );

  if (!allowed) {
    return (
      <div className="flex items-center justify-center gap-2 px-6 py-10 text-sm text-muted-foreground">
        <Spinner className="size-4" />
        <p>{t("checkingAccess")}</p>
      </div>
    );
  }

  const errorDescription = denied
    ? t("denied")
    : (sharedApiErrorMessage(boardQuery.error, commonErrors) ?? t("loadError"));

  return (
    <div className="flex flex-col gap-6">
      {!denied ? <LiveStatusBanner status={status} updatedAt={boardQuery.dataUpdatedAt} /> : null}

      {boardQuery.isPending ? (
        <BoardLoadingPlaceholder />
      ) : boardQuery.isError ? (
        <Alert variant="destructive">
          <CircleAlert aria-hidden="true" />
          <AlertTitle>{denied ? t("deniedTitle") : t("errorTitle")}</AlertTitle>
          <AlertDescription>
            <p>{errorDescription}</p>
            {!denied ? (
              <Button
                variant="outline"
                size="sm"
                className="mt-2"
                onClick={() => void boardQuery.refetch()}
              >
                {common("retry")}
              </Button>
            ) : null}
          </AlertDescription>
        </Alert>
      ) : board ? (
        <>
          <LiveCounts counts={board.counts} />
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(17rem,0.8fr)]">
            <PresenceTable rows={rows} directory={directory} />
            <LiveActivityRail activity={board.activity} directory={directory} />
          </div>
        </>
      ) : null}
    </div>
  );
}
