import type { LucideIcon } from "lucide-react";

import { cn } from "cn";

type EmptyStateProps = {
  icon?: LucideIcon;
  message: string;
  className?: string;
};

export function EmptyState({ icon: Icon, message, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed px-6 py-10 text-center",
        className,
      )}
    >
      {Icon ? <Icon className="size-5 text-muted-foreground" aria-hidden="true" /> : null}
      <p className="text-sm text-pretty text-muted-foreground">{message}</p>
    </div>
  );
}
