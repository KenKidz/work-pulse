import type { ReactNode } from "react";

type PayrollSectionHeaderProps = {
  id: string;
  title: string;
  description: string;
  children?: ReactNode;
};

export function PayrollSectionHeader({
  id,
  title,
  description,
  children,
}: PayrollSectionHeaderProps) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="space-y-1">
        <h2 id={id} className="text-lg leading-6 font-semibold tracking-tight">
          {title}
        </h2>
        <p className="max-w-2xl text-sm leading-5 text-pretty text-muted-foreground">
          {description}
        </p>
      </div>
      {children === undefined ? null : <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}
