"use client";

import { UserPlus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { Button } from "@/components/ui/button";

import { EmployeeFormDialog } from "./EmployeeFormDialog";

export function NewEmployeeButton() {
  const t = useTranslations("employees");
  const [open, setOpen] = useState(false);

  return (
    <>
      <Button onClick={() => setOpen(true)}>
        <UserPlus aria-hidden="true" />
        {t("table.newEmployee")}
      </Button>
      <EmployeeFormDialog open={open} onOpenChange={setOpen} employee={null} />
    </>
  );
}
