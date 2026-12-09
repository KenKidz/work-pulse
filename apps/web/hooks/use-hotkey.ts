"use client";

import { useEffect, useRef } from "react";

export function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
}

export function useHotkey(matches: (event: KeyboardEvent) => boolean, onTrigger: () => void): void {
  const matchesRef = useRef(matches);
  const triggerRef = useRef(onTrigger);

  useEffect(() => {
    matchesRef.current = matches;
    triggerRef.current = onTrigger;
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.isComposing || isEditableTarget(event.target)) return;
      if (!matchesRef.current(event)) return;
      event.preventDefault();
      triggerRef.current();
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);
}
