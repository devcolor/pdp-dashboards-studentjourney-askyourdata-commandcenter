/**
 * Sign-in's requests. The session's token is in an HttpOnly cookie the API sets: this code never sees it, and the
 * browser sends it with every request to the app's own /api/v1.
 */

import { apiRequest } from "@/lib/api-client";
import type { AiFeature, Role } from "@/services/command-center";

export const signInPath = "/auth/sign-in";
export const signOutPath = "/auth/sign-out";
export const mePath = "/me";

/** Mirrors Permission in server_application/app/core/access.py. */
export type Permission =
  | "dashboards.student"
  | "dashboards.student_support"
  | "dashboards.leadership"
  | "share.create"
  | "workspace.query"
  | "workspace.upload"
  | "insights.edit"
  | "command_center";

/** Mirrors MeRead in server_application/app/schemas/auth.py: who's signed in, and what they can do. */
export type Me = {
  id: string;
  name: string;
  email: string;
  roles: Role[];
  permissions: Permission[];
  /** The AI features given to them that their roles allow, whether or not AI is on now. */
  ai_features: AiFeature[];
};

/** Start a session; the API answers 401 for a wrong email or password, 429 after too many tries. */
export function signIn(email: string, password: string): Promise<void> {
  // Its 401 means a wrong password, so stay on the page and say so, rather than going to sign-in.
  return apiRequest<void>(signInPath, { method: "POST", json: { email, password }, signInOn401: false });
}

export function signOut(): Promise<void> {
  return apiRequest<void>(signOutPath, { method: "POST" });
}

/** Who's signed in. The API answers 401 when nobody is. */
export function fetchMe(): Promise<Me> {
  return apiRequest<Me>(mePath, { cache: "no-store" });
}
