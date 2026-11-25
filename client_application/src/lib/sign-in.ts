import { routes } from "@/lib/routes";

/**
 * The session cookie's name, as the API sets it: `__Host-pdp_session` over HTTPS, `pdp_session` in development
 * (session_cookie_name in server_application/app/core/config.py). The page never reads its value: it's HttpOnly.
 */
export const SESSION_COOKIE_NAMES = ["__Host-pdp_session", "pdp_session"] as const;

/**
 * Pages anyone may open without signing in: the cover, sign-in itself, an invite or reset link (the person can't
 * sign in yet), a share link (made for people outside the app), and Swagger UI (development only; the API turns it
 * off in production). Every other page needs a session (src/proxy.ts).
 */
export function isPublicPath(pathname: string): boolean {
  if (pathname === routes.home || pathname === routes.signIn || pathname === "/docs") return true;
  return ["/welcome/", "/share/", "/docs/"].some((prefix) => pathname.startsWith(prefix));
}

/** /sign-in, coming back to `page` (a path with its query) afterwards. */
export function signInPathFor(page: string): string {
  return `${routes.signIn}?next=${encodeURIComponent(page)}`;
}

/**
 * Where to go after signing in: `next`, the page that sent them to /sign-in, when it's one of this app's own pages,
 * or else Home, which goes on to their start page. A path, but not "//elsewhere.com" or "/\elsewhere.com", which browsers read as another
 * site: otherwise a crafted sign-in link could send someone off the app right after they sign in.
 */
export function pageAfterSignIn(next: string | null): string {
  if (next?.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\")) return next;
  return routes.landing;
}
