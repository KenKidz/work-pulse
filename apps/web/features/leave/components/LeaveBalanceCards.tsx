"use client";

import { CircleAlert, Wallet } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/empty-state";
import { Spinner } from "@/components/ui/spinner";
import { useAuth } from "@/features/auth/components/AuthGate";
import { useApiErrorTranslator } from "@/lib/api-errors";

import { leaveLoadError, useLeaveBalances, useLeaveTypes } from "../hooks/use-leave";
import type { LeaveBalance } from "../types";

export function LeaveBalanceCards() {
  const t = useTranslations("leave");
  const common = useTranslations("common.actions");
  const errors = useApiErrorTranslator("leave.errors");
  const { user } = useAuth();
  const employeeId = user.employee_id ?? null;
  const balancesQuery = useLeaveBalances(
    employeeId === null ? undefined : { employee_id: employeeId },
    employeeId !== null,
  );
  const typesQuery = useLeaveTypes(employeeId !== null);

  const balances = useMemo(
    () => (balancesQuery.data?.status === 200 ? balancesQuery.data.data : []),
    [balancesQuery.data],
  );
  const types = useMemo(
    () => (typesQuery.data?.status === 200 ? typesQuery.data.data : []),
    [typesQuery.data],
  );

  const codeById = useMemo(() => new Map(types.map((type) => [type.id, type.code])), [types]);

  const rows = useMemo(() => {
    const typeLabel = (balance: LeaveBalance) => {
      const code = codeById.get(balance.leave_type_id);
      return code ? t(`types.${code}`) : t("types.fallback");
    };
    return [...balances].sort(
      (a, b) => b.year - a.year || typeLabel(a).localeCompare(typeLabel(b)),
    );
  }, [balances, codeById, t]);

  if (employeeId === null) return null;

  return (
    <section aria-labelledby="leave-balances-title" className="flex flex-col gap-4">
      <div className="space-y-1">
        <h2 id="leave-balances-title" className="text-lg leading-6 font-semibold tracking-tight">
          {t("balances.title")}
        </h2>
        <p className="max-w-2xl text-sm leading-5 text-pretty text-muted-foreground">
          {t("balances.description")}
        </p>
      </div>

      {balancesQuery.isPending ? (
        <Card className="gap-0 rounded-md border-border py-0 shadow-none">
          <div className="flex items-center justify-center gap-2 px-6 py-10 text-sm text-muted-foreground">
            <Spinner className="size-4" />
            <p>{t("balances.loading")}</p>
          </div>
        </Card>
      ) : balancesQuery.isError ? (
        <Alert variant="destructive">
          <CircleAlert aria-hidden="true" />
          <AlertDescription>
            <p>{leaveLoadError(balancesQuery.error, errors, t("balances.loadError"))}</p>
            <Button
              variant="outline"
              size="sm"
              className="mt-2"
              onClick={() => void balancesQuery.refetch()}
            >
              {common("retry")}
            </Button>
          </AlertDescription>
        </Alert>
      ) : rows.length === 0 ? (
        <Card className="gap-0 rounded-md border-border py-0 shadow-none">
          <div className="p-4">
            <EmptyState icon={Wallet} message={t("balances.empty")} />
          </div>
        </Card>
      ) : (
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {rows.map((balance) => {
            const code = codeById.get(balance.leave_type_id);
            const label = code ? t(`types.${code}`) : t("types.fallback");
            return (
              <div
                key={`${balance.leave_type_id}-${balance.year}`}
                className="rounded-md border border-border bg-card p-4 sm:p-5"
              >
                <dt className="text-sm font-medium text-muted-foreground">
                  {label} · <span className="font-mono tabular-nums">{balance.year}</span>
                </dt>
                <dd className="mt-1.5 font-mono text-3xl leading-none font-semibold tabular-nums">
                  {balance.remaining_days}
                  <span className="ml-1.5 font-sans text-sm font-normal text-muted-foreground">
                    {t("balances.daysLeft")}
                  </span>
                </dd>
                <p className="mt-2 font-mono text-xs text-muted-foreground tabular-nums">
                  {t("balances.usedOf", {
                    used: balance.used_days,
                    entitlement: balance.entitlement_days,
                  })}
                </p>
              </div>
            );
          })}
        </dl>
      )}
    </section>
  );
}
