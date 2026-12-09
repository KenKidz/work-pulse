"use client";

import { KeyRound, LogOut } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import { useAuth } from "./AuthGate";
import { ChangePasswordDialog } from "./ChangePasswordDialog";
import { initialsFromEmail } from "../labels";
import { useSignOut } from "../hooks/use-auth";

export function UserMenu() {
  const t = useTranslations("auth.userMenu");
  const roles = useTranslations("auth.roles");
  const common = useTranslations("common.aria");
  const { user } = useAuth();
  const signOut = useSignOut();
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            className="size-11"
            aria-label={common("accountMenu", { email: user.email })}
          >
            <Avatar>
              <AvatarFallback>{initialsFromEmail(user.email) || "?"}</AvatarFallback>
            </Avatar>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-64">
          <DropdownMenuGroup>
            <DropdownMenuLabel className="flex flex-col gap-1.5">
              <span className="truncate font-normal text-muted-foreground" title={user.email}>
                {user.email}
              </span>
              <Badge variant="secondary">{roles(user.role)}</Badge>
            </DropdownMenuLabel>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuItem onSelect={() => setChangePasswordOpen(true)}>
              <KeyRound aria-hidden="true" />
              {t("changePassword")}
            </DropdownMenuItem>
            <DropdownMenuItem
              variant="destructive"
              disabled={signOut.isPending}
              onSelect={() => signOut.mutate()}
            >
              <LogOut aria-hidden="true" />
              {signOut.isPending ? t("signingOut") : t("signOut")}
            </DropdownMenuItem>
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>

      <ChangePasswordDialog open={changePasswordOpen} onOpenChange={setChangePasswordOpen} />
    </>
  );
}
