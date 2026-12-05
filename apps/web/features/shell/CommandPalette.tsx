"use client";

/**
 * ⌘K command palette trigger. The trigger and shortcut stay in the shell
 * chunk; the dialog body (and `cmdk`) loads on first open. The shortcut is
 * ignored while a text control owns the keystroke and during IME composition.
 */

import { SearchIcon } from "lucide-react";
import dynamic from "next/dynamic";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { useHotkey } from "@/hooks/use-hotkey";

const OPEN_COMMAND_PALETTE_EVENT = "workpulse:open-command-palette";

/** Open the shell's command palette from another chrome control (e.g. mobile sheet). */
export function requestOpenCommandPalette(): void {
  window.dispatchEvent(new CustomEvent(OPEN_COMMAND_PALETTE_EVENT));
}

const CommandPaletteDialog = dynamic(
  () => import("./command-palette-dialog").then((mod) => mod.CommandPaletteDialog),
  { ssr: false },
);

export function CommandPalette() {
  const common = useTranslations("common");
  const [open, setOpen] = useState(false);

  useHotkey(
    (event) =>
      (event.metaKey || event.ctrlKey) &&
      !event.altKey &&
      !event.shiftKey &&
      event.key.toLowerCase() === "k",
    () => setOpen((current) => !current),
  );

  useEffect(() => {
    const onOpenRequest = () => setOpen(true);
    window.addEventListener(OPEN_COMMAND_PALETTE_EVENT, onOpenRequest);
    return () => window.removeEventListener(OPEN_COMMAND_PALETTE_EVENT, onOpenRequest);
  }, []);

  return (
    <>
      <Button
        variant="outline"
        className="hidden gap-2 md:inline-flex"
        onClick={() => setOpen(true)}
        aria-keyshortcuts="Meta+K Control+K"
      >
        <SearchIcon aria-hidden="true" />
        <span>{common("actions.search")}</span>
        <kbd
          aria-hidden="true"
          className="rounded-sm border border-border bg-muted px-1.5 font-mono text-xs text-muted-foreground"
        >
          ⌘K
        </kbd>
      </Button>
      {open ? <CommandPaletteDialog open={open} onOpenChange={setOpen} /> : null}
    </>
  );
}
