import { type NextRequest, NextResponse } from "next/server";

import { isPublicPath, SESSION_COOKIE_NAMES, signInPathFor } from "@/lib/sign-in";

/**
 * Sends anyone without a session cookie to /sign-in, coming back to the page they asked for. It only checks that the
 * cookie is there, not that it works: the API decides that on every request, and a stale cookie's first request gets
 * a 401, which src/lib/api-client.ts turns into the same trip to /sign-in.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (isPublicPath(pathname)) return NextResponse.next();
  if (SESSION_COOKIE_NAMES.some((name) => request.cookies.has(name))) return NextResponse.next();
  return NextResponse.redirect(new URL(signInPathFor(`${pathname}${search}`), request.url));
}

export const config = {
  // Pages only: not the API (forwarded to it, which answers for itself; and it keeps uploads out of the proxy's body
  // buffer), not Next.js's own files, and not files like /favicon.ico. A literal, as Next.js requires.
  matcher: ["/((?!api/|_next/|.*\\..*).*)"],
};
