"use client";

/**
 * Positions settings table — loading/empty/error states, debounced search,
 * pagination, `include_archived` toggle, and role-gated Edit / Archive /
 * Restore actions. Client leaf.
 */

import {
  Archive,
  ArchiveRestore,
  Briefcase,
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

import { usePositionArchive, usePositions, usePositionRestore } from "../hooks/use-positions";
import { ORGANIZATION_MANAGE_ROLES } from "../roles";
import type { Position } from "../types";
import { ArchiveStatusBadge } from "./ArchiveStatusBadge";
import { PositionFormDialog } from "./PositionFormDialog";

const PAGE_SIZE = 20;

export function PositionsTable() {
  const t = useTranslations();
  const { user } = useAuth();
  const canManage = ORGANIZATION_MANAGE_ROLES.includes(user.role);

  const [includeArchived, setIncludeArchived] = useState(false);
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebouncedValue(searchInput);
  const [page, setPage] = useState(1);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Position | null>(null);

  const positionsQuery = usePositions({
    q: debouncedSearch || undefined,
    include_archived: includeArchived,
    page,
    page_size: PAGE_SIZE,
  });
  const archivePosition = usePositionArchive();
  const restorePosition = usePositionRestore();

  const listResponse = positionsQuery.data;
  const positions: Position[] =
    listResponse && listResponse.status === 200 ? listResponse.data.items : [];
  const pageInfo =
    listResponse && listResponse.status === 200 ? listResponse.data.page : null;

  function openCreate() {
    setEditing(null);
    setDialogOpen(true);
  }

  function openEdit(position: Position) {
    setEditing(position);
    setDialogOpen(true);
  }

  const emptyMessage = debouncedSearch
    ? t("organizations.filters.noMatches")
    : canManage
      ? t("organizations.positions.empty")
      : t("organizations.positions.emptyReadOnly");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-64">
          <Search
            aria-hidden="true"
            className="absolute top-1/2 left-2 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            aria-label={t("organizations.positions.searchAria")}
            placeholder={t("organizations.positions.searchPlaceholder")}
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
            {t("organizations.actions.newPosition")}
          </Button>
        ) : null}
      </div>

      <Card className="gap-0 overflow-hidden rounded-md border-border py-0 shadow-none">
        {positionsQuery.isPending ? (
          <div className="flex items-center justify-center gap-2 px-6 py-10 text-sm text-muted-foreground">
            <Spinner className="size-4" />
            <p>{t("organizations.positions.loading")}</p>
          </div>
        ) : positionsQuery.isError ? (
          <div className="p-4">
            <Alert variant="destructive">
              <CircleAlert aria-hidden="true" />
              <AlertDescription>
                <p>{t("organizations.positions.loadError")}</p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  onClick={() => void positionsQuery.refetch()}
                >
                  {t("common.actions.retry")}
                </Button>
              </AlertDescription>
            </Alert>
          </div>
        ) : positions.length === 0 ? (
          <div className="p-4">
            <EmptyState icon={Briefcase} message={emptyMessage} />
          </div>
        ) : (
          <>
            <p className="px-4 py-2 text-xs text-muted-foreground sm:hidden">
              {t("organizations.positions.swipe")}
            </p>
            <Table
              aria-label={t("organizations.positions.tableLabel")}
              containerLabel={t("organizations.positions.containerLabel")}
            >
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead className="pl-3">{t("organizations.positions.columns.title")}</TableHead>
                  <TableHead>{t("organizations.positions.columns.description")}</TableHead>
                  <TableHead>{t("organizations.positions.columns.status")}</TableHead>
                  {canManage ? (
                    <TableHead className="pr-3 text-right">
                      {t("organizations.positions.columns.actions")}
                    </TableHead>
                  ) : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {positions.map((position) => (
                  <TableRow key={position.id}>
                    <TableCell className="pl-3 font-medium">{position.title}</TableCell>
                    <TableCell className="max-w-64 truncate text-muted-foreground">
                      {position.description ?? "—"}
                    </TableCell>
                    <TableCell>
                      <ArchiveStatusBadge archivedAt={position.archived_at} />
                    </TableCell>
                    {canManage ? (
                      <TableCell className="pr-3 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            type="button"
                            variant="ghost"
                            size="xs"
                            className="min-h-11 sm:min-h-7"
                            aria-label={t("organizations.positions.editAria", {
                              title: position.title,
                            })}
                            onClick={() => openEdit(position)}
                          >
                            <Pencil aria-hidden="true" />
                            {t("common.actions.edit")}
                          </Button>
                          {position.archived_at ? (
                            <Button
                              type="button"
                              variant="ghost"
                              size="xs"
                              className="min-h-11 sm:min-h-7"
                              aria-label={t("organizations.positions.restoreAria", {
                                title: position.title,
                              })}
                              disabled={restorePosition.isPending}
                              onClick={() => restorePosition.mutate({ id: position.id })}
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
                              aria-label={t("organizations.positions.archiveAria", {
                                title: position.title,
                              })}
                              disabled={archivePosition.isPending}
                              onClick={() => archivePosition.mutate({ id: position.id })}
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
        <PositionFormDialog
          key={editing?.id ?? "new"}
          open={dialogOpen}
          onOpenChange={setDialogOpen}
          position={editing}
        />
      ) : null}
    </div>
  );
}
