"use client";

import { useSyncExternalStore } from "react";

const MOBILE_BREAKPOINT = 768;
const MOBILE_QUERY = `(max-width: ${MOBILE_BREAKPOINT - 1}px)`;

let mobileQueryList: MediaQueryList | null = null;

function getMediaQueryList(): MediaQueryList {
  mobileQueryList ??= window.matchMedia(MOBILE_QUERY);
  return mobileQueryList;
}

function subscribe(callback: () => void): () => void {
  const queryList = getMediaQueryList();
  queryList.addEventListener("change", callback);
  return () => queryList.removeEventListener("change", callback);
}

function getSnapshot(): boolean {
  return getMediaQueryList().matches;
}

function getServerSnapshot(): boolean {
  return false;
}

export function useIsMobile(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
