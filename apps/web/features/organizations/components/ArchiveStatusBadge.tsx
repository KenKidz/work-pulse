import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";

export function ArchiveStatusBadge({ archivedAt }: { archivedAt?: string | null }) {
  const t = useTranslations("organizations.status");

  return archivedAt ? (
    <Badge variant="muted">{t("archived")}</Badge>
  ) : (
    <Badge variant="success">{t("active")}</Badge>
  );
}
