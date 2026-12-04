/**
 * Proxy cookie-presence guard tests — keeps `proxy.ts` in lockstep with
 * `NAV_ITEMS` (plus `/notifications`) so newly added dashboard routes can
 * never silently drop out of server-side redirect protection.
 */

import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { NAV_ITEMS } from "@/components/destinations";
import { proxy } from "@/proxy";

function requestFor(pathname: string, withSession = false): NextRequest {
  const headers = withSession ? { cookie: "wp_session=test-token" } : undefined;
  return new NextRequest(`http://localhost:3000${pathname}`, { headers });
}

describe("proxy cookie guard", () => {
  const protectedPaths = Array.from(
    new Set([...NAV_ITEMS.map((item) => item.href), "/notifications"]),
  );

  it.each(protectedPaths)(
    "redirects unauthenticated visit to %s straight to /login",
    (pathname) => {
      const response = proxy(requestFor(pathname, false));
      expect(response.status).toBe(307);
      expect(response.headers.get("location")).toBe("http://localhost:3000/login");
    },
  );

  it.each(protectedPaths)("allows visit to %s when wp_session cookie is present", (pathname) => {
    const response = proxy(requestFor(pathname, true));
    expect(response.status).toBe(200);
    expect(response.headers.get("location")).toBeNull();
  });

  it("redirects /login to /dashboard when wp_session cookie is present", () => {
    const response = proxy(requestFor("/login", true));
    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe("http://localhost:3000/dashboard");
  });
});
