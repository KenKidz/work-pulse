import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/page-header";
import { OrganizationNav } from "@/features/organizations/components/OrganizationNav";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("organizations.settings");
  return { title: t("metadataTitle") };
}

export default async function OrganizationSettingsLayout({ children }: { children: ReactNode }) {
  const t = await getTranslations("organizations.settings");

  return (
    <section className="space-y-6">
      <PageHeader
        title={t("title")}
        description={t("description")}
      />
      <OrganizationNav />
      {children}
    </section>
  );
}
