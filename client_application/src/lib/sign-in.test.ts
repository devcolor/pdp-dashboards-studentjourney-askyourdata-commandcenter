import { describe, expect, test } from "bun:test";

import { routes } from "@/lib/routes";
import { isPublicPath, pageAfterSignIn, signInPathFor } from "@/lib/sign-in";

describe("pageAfterSignIn", () => {
  test("goes back to the app page that sent them to sign in", () => {
    expect(pageAfterSignIn("/student-support/gateway-courses")).toBe("/student-support/gateway-courses");
    expect(pageAfterSignIn("/command-center/people?status=pending")).toBe("/command-center/people?status=pending");
  });

  test("goes to the landing page when there's no page to go back to", () => {
    expect(pageAfterSignIn(null)).toBe(routes.landing);
    expect(pageAfterSignIn("")).toBe(routes.landing);
  });

  test("never leaves the app for another site", () => {
    for (const elsewhere of ["https://evil.example", "//evil.example", "/\\evil.example", "evil.example"]) {
      expect(pageAfterSignIn(elsewhere)).toBe(routes.landing);
    }
  });
});

describe("isPublicPath", () => {
  test("lets anyone open the cover, sign-in, invite and share links, and Swagger", () => {
    for (const path of ["/", "/sign-in", "/welcome/abc123", "/share/xyz789", "/docs", "/docs/oauth2-redirect"]) {
      expect(isPublicPath(path)).toBe(true);
    }
  });

  test("needs a session for every page of the app", () => {
    for (const path of [
      "/landing",
      "/student-support",
      "/command-center/people",
      "/sandbox",
      "/welcome",
      "/sign-in-x",
    ]) {
      expect(isPublicPath(path)).toBe(false);
    }
  });
});

describe("signInPathFor", () => {
  test("comes back to the page, query and all, which pageAfterSignIn then follows", () => {
    const path = signInPathFor("/command-center/people?status=pending");

    expect(path).toBe("/sign-in?next=%2Fcommand-center%2Fpeople%3Fstatus%3Dpending");
    expect(pageAfterSignIn(new URL(path, "http://localhost").searchParams.get("next"))).toBe(
      "/command-center/people?status=pending",
    );
  });
});
