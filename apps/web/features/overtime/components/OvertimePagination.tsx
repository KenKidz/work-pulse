"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

import type { Page } from "../types";

type OvertimePaginationProps = {
  page: Page;
  label: string;
  onPageChange: (page: number) => void;
};

export function OvertimePagination({ page, label, onPageChange }: OvertimePaginationProps) {
  const t = useTranslations("overtime.pagination");

  if (page.total_pages <= 1) return null;

  return (
    <div className="flex items-center justify-end gap-2 border-t px-4 py-3 text-sm">
      <Button
        variant="outline"
        size="sm"
        className="min-h-11 sm:min-h-7"
        aria-label={t("previousAria", { label })}
        disabled={page.page <= 1}
        onClick={() => onPageChange(page.page - 1)}
      >
        {t("previous")}
      </Button>
      <span className="font-mono text-muted-foreground tabular-nums">
        {t("pageOf", { page: page.page, total: page.total_pages })}
      </span>
      <Button
        variant="outline"
        size="sm"
        className="min-h-11 sm:min-h-7"
        aria-label={t("nextAria", { label })}
        disabled={page.page >= page.total_pages}
        onClick={() => onPageChange(page.page + 1)}
      >
        {t("next")}
      </Button>
    </div>
  );
}
