"use client";

/**
 * Self-service password change dialog — calls `PUT /api/v1/auth/password`.
 * Requires the current password, enforces the pinned 10..128 character bounds
 * and confirmation match client-side (the server remains the authority), and on
 * success revokes all sessions and routes back to `/login`. Client leaf.
 */

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { useApiErrorTranslator } from "@/lib/api-errors";

import { changePasswordFieldErrors, useChangeOwnPassword } from "../hooks/use-auth";

type ChangePasswordDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

type ChangePasswordValues = {
  current_password: string;
  new_password: string;
  confirm_password: string;
};

export function ChangePasswordDialog({ open, onOpenChange }: ChangePasswordDialogProps) {
  const t = useTranslations("auth.changePassword");
  const validation = useTranslations("auth.validation");
  const common = useTranslations("common.actions");
  const errors = useApiErrorTranslator("auth.errors");
  const [rootError, setRootError] = useState<string | null>(null);
  const changePassword = useChangeOwnPassword();

  const schema = z
    .object({
      current_password: z.string().min(1, validation("currentPasswordRequired")),
      new_password: z
        .string()
        .min(10, validation("passwordMin"))
        .max(128, validation("passwordMax")),
      confirm_password: z.string().min(1, validation("confirmPasswordRequired")),
    })
    .refine((values) => values.new_password === values.confirm_password, {
      path: ["confirm_password"],
      message: validation("passwordsMismatch"),
    });

  const form = useForm<ChangePasswordValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
  });

  function handleOpenChange(next: boolean) {
    if (!next) {
      setRootError(null);
      form.reset();
    }
    onOpenChange(next);
  }

  async function onSubmit(values: ChangePasswordValues) {
    setRootError(null);
    try {
      await changePassword.mutateAsync({
        data: {
          current_password: values.current_password,
          new_password: values.new_password,
        },
      });
      handleOpenChange(false);
    } catch (error) {
      const fieldErrors = changePasswordFieldErrors(error, errors);
      if (fieldErrors.current_password) {
        form.setError("current_password", {
          type: "server",
          message: fieldErrors.current_password,
        });
      }
      if (fieldErrors.root) {
        setRootError(fieldErrors.root);
      }
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>

        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <FormField
              control={form.control}
              name="current_password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>{t("currentPassword")}</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" autoComplete="current-password" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="new_password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>{t("newPassword")}</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" autoComplete="new-password" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="confirm_password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>{t("confirmPassword")}</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" autoComplete="new-password" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            {rootError ? (
              <p role="alert" className="text-sm text-destructive">
                {rootError}
              </p>
            ) : null}

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => handleOpenChange(false)}>
                {common("cancel")}
              </Button>
              <Button type="submit" disabled={changePassword.isPending}>
                {changePassword.isPending ? t("submitting") : t("submit")}
              </Button>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  );
}
