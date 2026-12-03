/** Whether AI answers at this college right now: on only when both the server and the college have it on. */

import { apiRequest } from "@/lib/api-client";

export const aiStatusPath = "/ai-status";

/** Mirrors AiStatusRead. Open to everyone: it says nothing private. */
type AiStatus = { ai_enabled: boolean; allowed_models: string[] };

export function fetchAiStatus(): Promise<AiStatus> {
  return apiRequest<AiStatus>(aiStatusPath, { cache: "no-store" });
}
