/** Why an AI feature can't use AI, said the same calm way on every page that has one. */

import { ApiError } from "@/lib/api-client";

/** As the server says: its readiness's `reason`, or a 503's `code` (server_application/app/services/ai_settings.py). */
export type AiUnavailable = "server_off" | "ai_off" | "models_not_allowed" | "api_key";

const REASONS: readonly string[] = ["server_off", "ai_off", "models_not_allowed", "api_key"] satisfies AiUnavailable[];

/** Whether AI can be used, as GET /askme-with-ai/status says for each tab. */
export type AiReadiness = { ready: boolean; reason: AiUnavailable | null; message: string | null };

/** The reason when a request was refused because AI can't be used; null for any other error. */
export function unavailableReason(error: unknown): AiUnavailable | null {
  if (!(error instanceof ApiError) || error.status !== 503) return null;
  const code = (error.body as { error?: { code?: string } } | undefined)?.error?.code;
  return code && REASONS.includes(code) ? (code as AiUnavailable) : null;
}

/**
 * What a page says while its AI can't be used. Off by the college's choice reads calm, not broken. `stillWorks` says
 * what the page still does without AI; `message` is the server's, naming what to change.
 */
export function describeUnavailable(
  reason: AiUnavailable,
  message: string,
  { feature, stillWorks }: { feature: string; stillWorks: string },
): { title: string; body: string; fix: string } {
  switch (reason) {
    case "server_off":
      return { title: "AI is turned off on Braid's server", body: stillWorks, fix: message };
    case "ai_off":
      return {
        title: "AI answers are turned off for your college",
        body: `Your college has chosen to keep AI off for now. ${stillWorks}`,
        fix: "A SuperAdmin can turn AI on in Command Center › AI Settings.",
      };
    case "models_not_allowed":
      return { title: `AI is on, but not for ${feature}`, body: stillWorks, fix: message };
    case "api_key":
      return { title: "AI isn't set up on this server yet", body: stillWorks, fix: message };
  }
}
