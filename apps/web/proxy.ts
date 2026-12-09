import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "wp_session";

const DASHBOARD_ROOTS = [
  "/dashboard",
  "/employees",
  "/attendance",
  "/leave",
  "/overtime",
  "/payroll",
  "/performance",
  "/reports",
  "/recruitment",
  "/command-center",
  "/notifications",
  "/profile",
  "/settings",
];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);
  const isDashboard = DASHBOARD_ROOTS.some(
    (root) => pathname === root || pathname.startsWith(`${root}/`),
  );

  if (isDashboard && !hasSession) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    return NextResponse.redirect(url);
  }

  if (pathname === "/login" && hasSession) {
    const url = request.nextUrl.clone();
    url.pathname = "/dashboard";
    url.search = "";
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/employees/:path*",
    "/attendance/:path*",
    "/leave/:path*",
    "/overtime/:path*",
    "/payroll/:path*",
    "/performance/:path*",
    "/reports/:path*",
    "/recruitment/:path*",
    "/command-center/:path*",
    "/notifications/:path*",
    "/profile/:path*",
    "/settings/:path*",
    "/login",
  ],
};
