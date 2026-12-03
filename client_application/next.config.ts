import type { NextConfig } from "next";

import { BACKEND_ORIGINS, type BackendEnvironment } from "./src/lib/backend-origins";

/** The environment, read the way src/lib/env.ts reads it (env.ts also rejects an unknown one when the app loads). */
const appEnv = (process.env.NEXT_PUBLIC_APP_ENV ??
  (process.env.NODE_ENV === "production" ? "production" : "development")) as BackendEnvironment;

/** Where API requests are forwarded: API_ORIGIN when it's set, otherwise the environment's default. */
const apiOrigin = (process.env.API_ORIGIN || BACKEND_ORIGINS[appEnv] || BACKEND_ORIGINS.development).replace(
  /\/+$/,
  "",
);

const nextConfig: NextConfig = {
  // Don't write an AGENTS.md into the app folder when the dev server starts: the kit ships no coding-agent config.
  agentRules: false,
  // Let the dev server answer pages opened at 127.0.0.1 as well as localhost (development only).
  allowedDevOrigins: ["127.0.0.1"],
  cacheComponents: true,
  // No "N" badge in development, so it stays off-screen when presenting; compile and runtime errors still show.
  devIndicators: false,
  // Images are served as the files in public/, not through /_next/image.
  images: { unoptimized: true },
  experimental: {
    // Longer than Ask with AI's 290 s budget, including JSON requests that cannot send heartbeats.
    // The same-origin proxy must not time out while the browser is still waiting for its report.
    proxyTimeout: 300_000,
    // How much of a request's body forwarding passes on (Next.js's default is 10 MB; past it, the rest is dropped and
    // the API waits until proxyTimeout). The API takes files up to 10 MB, and the upload page refuses bigger ones
    // before sending, so 11 MB leaves room for the form around the file.
    proxyClientMaxBodySize: "11mb",
  },
  async redirects() {
    return [
      // Student Journey's PDP-only tabs were removed (they repeated other sections); old links land on the page.
      ...["age-group", "entry-season", "tribal-affiliation"].map((tab) => ({
        source: `/student-journey/${tab}`,
        destination: "/student-journey",
        permanent: false,
      })),
      // SQL Workspace became Analyst Workspace; its query editor is SQL Playground, at the section's root.
      { source: "/sql-workspace/:path*", destination: "/analyst-workspace", permanent: true },
      // Faculty became Student Support; old links land on the same tab (`:path*` matches /faculty itself too).
      { source: "/faculty/:path*", destination: "/student-support/:path*", permanent: true },
      // Student Journey's College data became Overview, then Resources & References, its last page.
      { source: "/student-journey/college-data", destination: "/student-journey/resources", permanent: true },
      { source: "/student-journey/overview", destination: "/student-journey/resources", permanent: true },
    ];
  },
  // The browser calls the API at this app's own address, and these forward each call to the API, so the cookies the
  // API sets (sign-in's session) are the app's own. Returned as a list, they're tried after the app's files and fixed
  // pages but before dynamic routes, so [section] never catches /api or /docs.
  async rewrites() {
    return [
      { source: "/api/v1/:path*", destination: `${apiOrigin}/api/v1/:path*` },
      // Swagger UI (the API turns it off in production): through the same address, "Try it out" calls go here too.
      { source: "/docs", destination: `${apiOrigin}/docs` },
      { source: "/docs/:path+", destination: `${apiOrigin}/docs/:path+` },
    ];
  },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
