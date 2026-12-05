/**
 * Locale resolution and production English fallback helpers.
 */

import { describe, expect, it } from "vitest";

import { DEFAULT_LOCALE, resolveLocale } from "@/i18n/config";
import { deepMergeFallback, lookupMessage, messagesFor } from "@/i18n/messages";

describe("resolveLocale", () => {
  it("keeps supported locales and falls back to English otherwise", () => {
    expect(resolveLocale("en")).toBe("en");
    expect(resolveLocale("vi")).toBe("vi");
    expect(resolveLocale("fr")).toBe(DEFAULT_LOCALE);
    expect(resolveLocale(undefined)).toBe(DEFAULT_LOCALE);
    expect(resolveLocale(123)).toBe(DEFAULT_LOCALE);
  });
});

describe("messagesFor and fallback helpers", () => {
  it("fills missing nested keys from the base catalog without mutating inputs", () => {
    const base = { common: { save: "Save", cancel: "Cancel" } };
    const partial = { common: { save: "Lưu" } };

    expect(deepMergeFallback(base, partial)).toEqual({
      common: { save: "Lưu", cancel: "Cancel" },
    });
    expect(partial).toEqual({ common: { save: "Lưu" } });
  });

  it("returns merged catalogs in production fallback mode and direct catalogs in dev mode", () => {
    const devVi = messagesFor("vi", { fallbackToDefault: false });
    const prodVi = messagesFor("vi", { fallbackToDefault: true });

    expect(lookupMessage(devVi, "nav", "dashboard")).toBe("Bảng điều khiển");
    expect(lookupMessage(prodVi, "nav", "dashboard")).toBe("Bảng điều khiển");
  });
});
