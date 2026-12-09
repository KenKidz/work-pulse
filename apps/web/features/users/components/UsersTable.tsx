"use client";

import { CircleAlert, Search, UserPlus, Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/empty-state";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

import { useDebouncedValue } from "@/hooks/use-debounced-value";

import { useTranslations } from "next-intl";

import { useAuth } from "@/features/auth/components/AuthGate";
import { MANAGE_USER_ROLES } from "@/components/destinations";

import { useUserActivate, useUsers } from "../hooks/use-users";
import type { ListUsersParams, Role, User } from "../types";
import { DeactivateDialog } from "./DeactivateDialog";
import { ResetPasswordDialog } from "./ResetPasswordDialog";
import { UserFormDialog } from "./UserFormDialog";
import { ALL_ROLES, accountStatusVariant } from "./labels";

export const ANY = "any";

export const USERS_PAGE_SIZE = 20;

function FiltersRow({
  params,
  onChange,
}: {
  params: ListUsersParams;
  onChange: (next: Partial<ListUsersParams>) => void;
}) {
  const roles = useTranslations("auth.roles");
  const t = useTranslations("users");

  return (
    <div className="flex flex-wrap items-center gap-2" data-testid="user-filters">
      <div className="relative w-full sm:w-64">
        <Search className="absolute top-1/2 left-2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          aria-label={t("filters.searchAria")}
          placeholder={t("filters.searchPlaceholder")}
          className="w-full pl-8"
          value={params.q ?? ""}
          onChange={(event) => onChange({ q: event.target.value || undefined })}
        />
      </div>

      <Select
        value={params.role ?? ANY}
        onValueChange={(value) =>
          onChange({ role: value === ANY ? undefined : (value as Role), page: 1 })
        }
      >
        <SelectTrigger aria-label={t("filters.roleAria")} className="w-full sm:w-44">
          <SelectValue placeholder={t("filters.allRoles")} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ANY}>{t("filters.allRoles")}</SelectItem>
          {ALL_ROLES.map((role) => (
            <SelectItem key={role} value={role}>
              {roles(role)}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={params.active === undefined ? ANY : params.active ? "active" : "inactive"}
        onValueChange={(value) =>
          onChange({
            active: value === "active" ? true : value === "inactive" ? false : undefined,
            page: 1,
          })
        }
      >
        <SelectTrigger aria-label={t("filters.statusAria")} className="w-full sm:w-40">
          <SelectValue placeholder={t("filters.allStatuses")} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ANY}>{t("filters.allStatuses")}</SelectItem>
          <SelectItem value="active">{t("filters.active")}</SelectItem>
          <SelectItem value="inactive">{t("filters.inactive")}</SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
}

type UsersTableState = {
  editing: User | null;
  formOpen: boolean;
  deactivating: User | null;
  resetting: User | null;
};

export function UsersTable() {
  const roles = useTranslations("auth.roles");
  const t = useTranslations("users");
  const common = useTranslations("common.actions");
  const router = useRouter();
  const { user } = useAuth();
  const [params, setParams] = useState<ListUsersParams>({ page: 1, page_size: USERS_PAGE_SIZE });
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebouncedValue(searchInput);
  const [state, setState] = useState<UsersTableState>({
    editing: null,
    formOpen: false,
    deactivating: null,
    resetting: null,
  });

  const activate = useUserActivate();

  const allowed = user !== null && MANAGE_USER_ROLES.includes(user.role);

  useEffect(() => {
    if (user !== null && !allowed) {
      router.replace("/dashboard");
    }
  }, [user, allowed, router]);

  const usersQuery = useUsers({ ...params, q: debouncedSearch || undefined });
  const listResponse = usersQuery.data;
  const users = listResponse && listResponse.status === 200 ? listResponse.data.items : [];
  const page = listResponse && listResponse.status === 200 ? listResponse.data.page : null;

  function change(next: Partial<ListUsersParams>) {
    if ("q" in next) {
      setSearchInput(next.q ?? "");
      setParams((current) => (current.page === 1 ? current : { ...current, page: 1 }));
      return;
    }
    setParams((current) => ({ ...current, ...next }));
  }

  if (user === null || !allowed) {
    return (
      <div className="flex items-center justify-center gap-2 px-6 py-10 text-sm text-muted-foreground">
        <Spinner className="size-4" />
        <p>{t("table.checkingAccess")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <FiltersRow params={{ ...params, q: searchInput }} onChange={change} />
        <Button
          className="ml-auto"
          onClick={() =>
            setState({ editing: null, formOpen: true, deactivating: null, resetting: null })
          }
        >
          <UserPlus />
          {t("table.newUser")}
        </Button>
      </div>

      <Card className="gap-0 overflow-hidden rounded-md border-border py-0 shadow-none">
        {usersQuery.isPending ? (
          <div className="flex items-center justify-center gap-2 px-6 py-10 text-sm text-muted-foreground">
            <Spinner className="size-4" />
            <p>{t("table.loading")}</p>
          </div>
        ) : usersQuery.isError ? (
          <div className="p-4">
            <Alert variant="destructive">
              <CircleAlert aria-hidden="true" />
              <AlertDescription>
                <p>{t("table.loadError")}</p>
                <Button
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  onClick={() => void usersQuery.refetch()}
                >
                  {common("retry")}
                </Button>
              </AlertDescription>
            </Alert>
          </div>
        ) : users.length === 0 ? (
          <div className="p-4">
            <EmptyState icon={Users} message={t("table.empty")} />
          </div>
        ) : (
          <>
            <p className="px-4 py-2 text-xs text-muted-foreground sm:hidden">{t("table.swipe")}</p>
            <Table aria-label={t("table.label")} containerLabel={t("table.containerLabel")}>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead className="pl-3">{t("table.columns.email")}</TableHead>
                  <TableHead>{t("table.columns.role")}</TableHead>
                  <TableHead>{t("table.columns.employee")}</TableHead>
                  <TableHead>{t("table.columns.status")}</TableHead>
                  <TableHead className="pr-3 text-right">{t("table.columns.actions")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {users.map((row) => (
                  <TableRow key={row.id}>
                    <TableCell className="pl-3 font-medium">{row.email}</TableCell>
                    <TableCell>{roles(row.role)}</TableCell>
                    <TableCell>
                      {row.employee_id ? (
                        <span className="text-sm text-muted-foreground">
                          {t("table.employeeFallback", { id: row.employee_id.slice(-4) })}
                        </span>
                      ) : (
                        <span className="text-sm text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={accountStatusVariant(row.active)}
                        data-status={row.active ? "active" : "inactive"}
                      >
                        {row.active ? t("filters.active") : t("filters.inactive")}
                      </Badge>
                    </TableCell>
                    <TableCell className="pr-3 text-right">
                      <div className="inline-flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="xs"
                          className="min-h-11 sm:min-h-7"
                          aria-label={t("table.editAria", { email: row.email })}
                          onClick={() =>
                            setState({
                              editing: row,
                              formOpen: true,
                              deactivating: null,
                              resetting: null,
                            })
                          }
                        >
                          {t("table.edit")}
                        </Button>
                        <Button
                          variant="ghost"
                          size="xs"
                          className="min-h-11 sm:min-h-7"
                          aria-label={t("table.resetAria", { email: row.email })}
                          onClick={() =>
                            setState({
                              editing: null,
                              formOpen: false,
                              deactivating: null,
                              resetting: row,
                            })
                          }
                        >
                          {t("table.resetPassword")}
                        </Button>
                        {row.active ? (
                          <Button
                            variant="ghost"
                            size="xs"
                            className="min-h-11 sm:min-h-7"
                            aria-label={t("table.deactivateAria", { email: row.email })}
                            onClick={() =>
                              setState({
                                editing: null,
                                formOpen: false,
                                deactivating: row,
                                resetting: null,
                              })
                            }
                          >
                            {t("table.deactivate")}
                          </Button>
                        ) : (
                          <Button
                            variant="ghost"
                            size="xs"
                            className="min-h-11 sm:min-h-7"
                            aria-label={t("table.activateAria", { email: row.email })}
                            disabled={activate.isPending}
                            onClick={() =>
                              void activate.mutateAsync({ id: row.id }).catch(() => undefined)
                            }
                          >
                            {t("table.activate")}
                          </Button>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>

            {page && page.total_pages > 1 ? (
              <div className="flex items-center justify-end gap-2 border-t px-4 py-3 text-sm">
                <Button
                  variant="outline"
                  size="sm"
                  aria-label={t("table.previousAria")}
                  disabled={page.page <= 1}
                  onClick={() => change({ page: page.page - 1 })}
                >
                  {t("table.previous")}
                </Button>
                <span className="text-muted-foreground">
                  {t("table.pageOf", { page: page.page, total: page.total_pages })}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  aria-label={t("table.nextAria")}
                  disabled={page.page >= page.total_pages}
                  onClick={() => change({ page: page.page + 1 })}
                >
                  {t("table.next")}
                </Button>
              </div>
            ) : null}
          </>
        )}
      </Card>

      <UserFormDialog
        key={state.editing?.id ?? "new"}
        open={state.formOpen}
        onOpenChange={(formOpen) => setState((current) => ({ ...current, formOpen }))}
        user={state.editing}
      />
      <DeactivateDialog
        open={state.deactivating !== null}
        onOpenChange={(open) =>
          setState((current) => (open ? current : { ...current, deactivating: null }))
        }
        user={state.deactivating}
      />
      <ResetPasswordDialog
        open={state.resetting !== null}
        onOpenChange={(open) =>
          setState((current) => (open ? current : { ...current, resetting: null }))
        }
        user={state.resetting}
      />
    </div>
  );
}
