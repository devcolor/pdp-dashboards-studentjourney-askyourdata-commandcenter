/**
 * Which environment the client is running in, and the settings for each one.
 *
 * Next.js only knows `development` and `production` (via NODE_ENV), so the app reads its own
 * NEXT_PUBLIC_APP_ENV, the same idea as APP_ENV on the server:
 *
 *   bun run dev            -> development (unless NEXT_PUBLIC_APP_ENV says otherwise)
 *   bun run build          -> production
 *   bun run build:staging  -> staging
 *
 * The browser calls the API at this app's own address, /api/v1, in every environment; next.config.ts forwards each
 * call to where the API runs for that environment (src/lib/backend-origins.ts, or API_ORIGIN).
 *
 * Client values are public (they ship to the browser), so per-environment defaults live here in
 * code. Any value can be overridden with an environment variable, e.g. NEXT_PUBLIC_API_BASE_URL.
 * NEXT_PUBLIC_ variables are fixed at build time: rebuild after changing them.
 */

const ENVIRONMENTS = ["development", "staging", "production"] as const;

type Environment = (typeof ENVIRONMENTS)[number];

/** The API, at the app's own address. Only code running in the browser calls it, so a path is enough. */
const API_BASE_PATH = "/api/v1";

function isEnvironment(value: string): value is Environment {
  return (ENVIRONMENTS as readonly string[]).includes(value);
}

function resolveEnvironment(): Environment {
  const value =
    process.env.NEXT_PUBLIC_APP_ENV ?? (process.env.NODE_ENV === "production" ? "production" : "development");

  if (!isEnvironment(value)) {
    throw new Error(`NEXT_PUBLIC_APP_ENV="${value}" is not valid. Use one of: ${ENVIRONMENTS.join(", ")}.`);
  }
  return value;
}

/** Swagger UI: /docs, forwarded like the API, unless NEXT_PUBLIC_API_BASE_URL sends the browser to an API elsewhere. */
function resolveApiDocsUrl(appEnv: Environment, apiBaseUrl: string): string | null {
  if (appEnv === "production") return null;
  return apiBaseUrl.startsWith("/") ? "/docs" : new URL("/docs", apiBaseUrl).toString();
}

const appEnv = resolveEnvironment();
const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || API_BASE_PATH;

export const env = {
  appEnv,
  isDevelopment: appEnv === "development",
  apiBaseUrl,
  /** Swagger UI. The API disables it in production, so there is nothing to link to there. */
  apiDocsUrl: resolveApiDocsUrl(appEnv, apiBaseUrl),
  /** The /sandbox pages (API Requests, Knowledge Library): developer tools, for local development only. */
  sandboxEnabled: process.env.NEXT_PUBLIC_SANDBOX_ENABLED
    ? process.env.NEXT_PUBLIC_SANDBOX_ENABLED === "true"
    : appEnv === "development",
} as const;
