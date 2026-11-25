/**
 * Where the API runs, for each environment (the same three as src/lib/env.ts).
 *
 * The browser never calls these addresses. It calls /api/v1 on the app's own address, and next.config.ts forwards
 * those requests here, so cookies the API sets (sign-in's session) belong to the app's domain. API_ORIGIN overrides
 * the default; it's read when the dev server starts or the app is built, and never reaches the browser.
 *
 * No imports, so next.config.ts can read this file.
 */
export const BACKEND_ORIGINS = {
  development: "http://localhost:8000",
  // Placeholders: replace with real URLs when staging and production exist.
  staging: "https://api.staging.example.com",
  production: "https://api.example.com",
} as const;

export type BackendEnvironment = keyof typeof BACKEND_ORIGINS;
