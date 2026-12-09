"use client";

import { ShieldX } from "lucide-react";

import { EmptyState } from "@/components/empty-state";

export function PerformanceDeniedState({ message }: { message: string }) {
  return <EmptyState icon={ShieldX} message={message} />;
}
