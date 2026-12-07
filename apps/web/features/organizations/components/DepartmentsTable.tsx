"use client";

/**
 * Departments settings table — loading/empty/error states, debounced search,
 * pagination, `include_archived` toggle, and role-gated Edit / Archive /
 * Restore actions. Client leaf.
 */

import {
  Archive,
  ArchiveRestore,
  Building2,
  Check,
  CircleAlert,
  Pencil,
  Plus,
  Search,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/empty-state";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/features/auth/components/AuthGate";
import { useDebouncedValue } from "@/hooks/use-debounced-value";

import {
  useDepartmentArchive,
  useDepartments,
  useDepartmentRestore,
} from "../hooks/use-departments";
import { ORGANIZATION_MANAGE_ROLES } from "../roles";
import type { Department } from "../types";
import { ArchiveStatusBadge } from "./ArchiveStatusBadge";
import { DepartmentFormDialog } from "./DepartmentFormDialog";

const PAGE_SIZE = 20;

export function DepartmentsTable() {
  const t = useTranslations();
  const { user } = useAuth();
  const canManage = ORGANIZATION_MANAGE_ROLES.includes(user.role);

  const [includeArchived, setIncludeArchived] = useState(false);
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebouncedValue(searchInput);
  const [page, setPage] = useState(1);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Department | null>(null);

  const departmentsQuery = useDepartments({
    q: debouncedSearch || undefined,
    include_archived: includeArchived,
    page,
    page_size: PAGE_SIZE,
  });
  // Resolve parent names even when the parent is archived or on another page.
  const lookupQuery = useDepartments({ include_archived: true, page_size: 100 });
  const archiveDepartment = useDepartmentArchive();
  const restoreDepartment = useDepartmentRestore();

  const listResponse = departmentsQuery.data;
  const departments: Department[] =
    listResponse && listResponse.status === 200 ? listResponse.data.items : [];
  const pageInfo =
    listResponse && listResponse.status === 200 ? listResponse.data.page : null;

  const lookupItems: Department[] =
    lookupQuery.data && lookupQuery.data.status === 200 ? lookupQuery.data.data.items : [];
  const departmentById = new Map<string, Department>(
    [...lookupItems, ...departments].map((department) => [department.id, department]),
  );

  function openCreate() {
    setEditing(null);
    setDialogOpen(true);
  }

  function openEdit(department: Department) {
    setEditing(department);
    setDialogOpen(true);
  }

  function renderParentName(parentId: string | null | undefined) {
    if (!parentId) return "—";
    const parent = departmentById.get(parentId);
    if (!parent) return t("organizations.departments.archivedParentFallback");
    return parent.archived_at
      ? t("organizations.departments.archivedParentSuffix", { name: parent.name })
      : parent.name;
  }

  const emptyMessage = debouncedSearch
    ? t("organizations.filters.noMatches")
    : canManage
      ? t("organizations.departments.empty")
      : t("organizations.departments.emptyReadOnly");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-64">
          <Search
            aria-hidden="true"
            className="absolute top-1/2 left-2 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            aria-label={t("organizations.departments.searchAria")}
            placeholder={t("organizations.departments.searchPlaceholder")}
            className="w-full pl-8"
            value={searchInput}
            onChange={(event) => {
              setSearchInput(event.target.value);
              setPage(1);
            }}
          />
        </div>
        <Button
          type="button"
          variant={includeArchived ? "secondary" : "outline"}
          aria-pressed={includeArchived}
          onClick={() => {
            setIncludeArchived((value) => !value);
            setPage(1);
          }}
        >
          {includeArchived ? <Check aria-hidden="true" /> : null}
          {t("organizations.actions.includeArchived")}
        </Button>
        {canManage ? (
          <Button type="button" className="ml-auto" onClick={openCreate}>
            <Plus aria-hidden="true" />
            {t("organizations.actions.newDepartment")}
          </Button>
        ) : null}
      </div>

      <Card className="gap-0 overflow-hidden rounded-md border-border py-0 shadow-none">
        {departmentsQuery.isPending ? (
          <div className="flex items-center justify-center gap-2 px-6 py-10 text-sm text-muted-foreground">
            <Spinner className="size-4" />
            <p>{t("organizations.departments.loading")}</p>
          </div>
        ) : departmentsQuery.isError ? (
          <div className="p-4">
            <Alert variant="destructive">
              <CircleAlert aria-hidden="true" />
              <AlertDescription>
                <p>{t("organizations.departments.loadError")}</p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  onClick={() => void departmentsQuery.refetch()}
                >
                  {t("common.actions.retry")}
                </Button>
              </AlertDescription>
            </Alert>
          </div>
        ) : departments.length === 0 ? (
          <div className="p-4">
            <EmptyState icon={Building2} message={emptyMessage} />
          </div>
        ) : (
          <>
            <p className="px-4 py-2 text-xs text-muted-foreground sm:hidden">
              {t("organizations.departments.swipe")}
            </p>
            <Table
              aria-label={t("organizations.departments.tableLabel")}
              containerLabel={t("organizations.departments.containerLabel")}
            >
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead className="pl-3">{t("organizations.departments.columns.name")}</TableHead>
                  <TableHead>{t("organizations.departments.columns.parent")}</TableHead>
                  <TableHead>{t("organizations.departments.columns.status")}</TableHead>
                  {canManage ? (
                    <TableHead className="pr-3 text-right">
                      {t("organizations.departments.columns.actions")}
                    </TableHead>
                  ) : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {departments.map((department) => (
                  <TableRow key={department.id}>
                    <TableCell className="pl-3 font-medium">{department.name}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {renderParentName(department.parent_department_id)}
                    </TableCell>
                    <TableCell>
                      <ArchiveStatusBadge archivedAt={department.archived_at} />
                    </TableCell>
                    {canManage ? (
                      <TableCell className="pr-3 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            type="button"
                            variant="ghost"
                            size="xs"
                            className="min-h-11 sm:min-h-7"
                            aria-label={t("organizations.departments.editAria", {
                              name: department.name,
                            })}
                            onClick={() => openEdit(department)}
                          >
                            <Pencil aria-hidden="true" />
                            {t("common.actions.edit")}
                          </Button>
                          {department.archived_at ? (
                            <Button
                              type="button"
                              variant="ghost"
                              size="xs"
                              className="min-h-11 sm:min-h-7"
                              aria-label={t("organizations.departments.restoreAria", {
                                name: department.name,
                              })}
                              disabled={restoreDepartment.isPending}
                              onClick={() => restoreDepartment.mutate({ id: department.id })}
                            >
                              <ArchiveRestore aria-hidden="true" />
                              {t("common.actions.restore")}
                            </Button>
                          ) : (
                            <Button
                              type="button"
                              variant="ghost"
                              size="xs"
                              className="min-h-11 sm:min-h-7"
                              aria-label={t("organizations.departments.archiveAria", {
                                name: department.name,
                              })}
                              disabled={archiveDepartment.isPending}
                              onClick={() => archiveDepartment.mutate({ id: department.id })}
                            >
                              <Archive aria-hidden="true" />
                              {t("common.actions.archive")}
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    ) : null}
                  </TableRow>
                ))}
              </TableBody>
            </Table>

            {pageInfo && pageInfo.total_pages > 1 ? (
              <div className="flex items-center justify-end gap-2 border-t px-4 py-3 text-sm">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-label={t("organizations.filters.previousAria")}
                  disabled={pageInfo.page <= 1}
                  onClick={() => setPage((current) => Math.max(1, current - 1))}
                >
                  {t("organizations.filters.previous")}
                </Button>
                <span className="text-muted-foreground">
                  {t("organizations.filters.pageOf", {
                    page: pageInfo.page,
                    total: pageInfo.total_pages,
                  })}
                </span>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-label={t("organizations.filters.nextAria")}
                  disabled={pageInfo.page >= pageInfo.total_pages}
                  onClick={() => setPage((current) => current + 1)}
                >
                  {t("organizations.filters.next")}
                </Button>
              </div>
            ) : null}
          </>
        )}
      </Card>

      {canManage ? (
        <DepartmentFormDialog
          key={editing?.id ?? "new"}
          open={dialogOpen}
          onOpenChange={setDialogOpen}
          department={editing}
          currentParent={
            editing?.parent_department_id
              ? (departmentById.get(editing.parent_department_id) ?? null)
              : null
          }
        />
      ) : null}
    </div>
  );
}
