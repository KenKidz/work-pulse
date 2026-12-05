/**
 * The only place a locale maps to its catalog. Static importers keep
 * Turbopack's module graph explicit (no dynamic `messages/${locale}.json`
 * specifier) and let TypeScript infer the message shape.
 */

import type { AbstractIntlMessages } from "next-intl";

import en from "@/messages/en";
import vi from "@/messages/vi";

import { DEFAULT_LOCALE, type Locale } from "./config";

const CATALOGS = { en, vi } satisfies Record<Locale, AbstractIntlMessages>;

function isPlainRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Fill any missing keys in `override` from `base` without mutating either input.
 */
export function deepMergeFallback(
  base: AbstractIntlMessages,
  override: AbstractIntlMessages,
): AbstractIntlMessages {
  const result: Record<string, unknown> = { ...base };
  for (const [key, value] of Object.entries(override)) {
    const baseValue = result[key];
    if (isPlainRecord(baseValue) && isPlainRecord(value)) {
      result[key] = deepMergeFallback(
        baseValue as AbstractIntlMessages,
        value as AbstractIntlMessages,
      );
    } else if (value !== undefined) {
      result[key] = value;
    }
  }
  return result as AbstractIntlMessages;
}

const mergedCache: Partial<Record<Locale, AbstractIntlMessages>> = {};

export function messagesFor(
  locale: Locale,
  options?: { fallbackToDefault?: boolean },
): AbstractIntlMessages {
  const fallbackToDefault = options?.fallbackToDefault ?? process.env.NODE_ENV === "production";
  if (!fallbackToDefault || locale === DEFAULT_LOCALE) {
    return CATALOGS[locale];
  }
  return (mergedCache[locale] ??= deepMergeFallback(CATALOGS[DEFAULT_LOCALE], CATALOGS[locale]));
}

/** Resolve a dotted `namespace` + `key` path inside a catalog, or `null`. */
export function lookupMessage(
  catalog: AbstractIntlMessages,
  namespace: string | undefined,
  key: string,
): string | null {
  const parts = [...(namespace ? namespace.split(".") : []), ...key.split(".")];
  let current: unknown = catalog;
  for (const part of parts) {
    if (!isPlainRecord(current)) return null;
    current = current[part];
  }
  return typeof current === "string" ? current : null;
}
