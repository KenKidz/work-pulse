import type { ComponentProps } from "react";

import type { Badge } from "@/components/ui/badge";

import type { PresenceRowStatus } from "./types";

type BadgeVariant = ComponentProps<typeof Badge>["variant"];

export const presenceStatusVariant: Record<PresenceRowStatus, BadgeVariant> = {
  present: "success",
  remote: "muted",
  checked_out: "outline",
  absent: "destructive",
  on_leave: "secondary",
};
