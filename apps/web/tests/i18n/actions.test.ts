/**
 * Locale server action — only known locales reach the cookie; a hand-crafted
 * invalid value must leave the current preference untouched.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const cookieSet = vi.hoisted(() => vi.fn());

vi.mock("next/headers", () => ({
  cookies: async () => ({ set: cookieSet }),
}));

import { setLocale } from "@/i18n/actions";
import { isLocaleCookieSecure, LOCALE_COOKIE } from "@/i18n/config";

describe("setLocale", () => {
  beforeEach(() => {
    cookieSet.mockReset();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("persists a supported locale", async () => {
    await setLocale("vi");
    expect(cookieSet).toHaveBeenCalledWith(
      LOCALE_COOKIE,
      "vi",
      expect.objectContaining({ path: "/", sameSite: "lax" }),
    );
  });

  it("ignores an unsupported locale", async () => {
    await setLocale("fr");
    expect(cookieSet).not.toHaveBeenCalled();
  });

  it("respects SESSION_COOKIE_SECURE over NODE_ENV in production", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("SESSION_COOKIE_SECURE", "false");
    expect(isLocaleCookieSecure()).toBe(false);
    await setLocale("vi");
    expect(cookieSet).toHaveBeenCalledWith(
      LOCALE_COOKIE,
      "vi",
      expect.objectContaining({ secure: false }),
    );

    cookieSet.mockReset();
    vi.stubEnv("SESSION_COOKIE_SECURE", "true");
    expect(isLocaleCookieSecure()).toBe(true);
    await setLocale("en");
    expect(cookieSet).toHaveBeenCalledWith(
      LOCALE_COOKIE,
      "en",
      expect.objectContaining({ secure: true }),
    );
  });
});
