/** Askme with AI: one switch opens both tabs, Askme Analyst and Askme What-If, under one address. */

import type { AiReadiness } from "@/lib/ai-unavailable";
import { apiRequest } from "@/lib/api-client";

export const askmeWithAiPath = "/askme-with-ai";
export const askmeWithAiStatusPath = `${askmeWithAiPath}/status`;

/** Each tab's AI readiness, and the server's own check for student identifiers, run before a question is sent. */
export type AskmeWithAiStatus = {
  analyst: AiReadiness;
  what_if: AiReadiness;
  identifier_pattern: string;
  identifier_warning: string;
};

/** Whether each tab can use AI right now; if not, why and what to change. */
export function fetchAskmeWithAiStatus(): Promise<AskmeWithAiStatus> {
  return apiRequest(askmeWithAiStatusPath, { cache: "no-store" });
}
