/**
 * Askme Analyst: a question in plain English, answered as an insight to save. AI writes only the recipe;
 * the server runs it for the college, so the chart, its query and the bullets are what the saved insight will show.
 */

import { ApiError, apiNdjsonStream, apiRequest } from "@/lib/api-client";
import type { AiUnavailable } from "@/lib/ai-unavailable";
import type { AskmeStep } from "@/lib/askme-analyst";
import type { Answer } from "@/lib/ask";
import type { InsightRef } from "@/lib/insight-builder";
import { newQuestion, toAnswer, type InsightAnswer } from "@/services/ask";
import { askmeWithAiPath } from "@/services/askme-with-ai";
import type { CollegeId } from "@/services/charts";
import type { SavableInsight } from "@/services/insight-library";
import type { WhatIfChoice } from "@/services/what-if";

const askmeAnalystPath = `${askmeWithAiPath}/analyst`;
export const askmeAnalystSimilarPath = `${askmeAnalystPath}/similar`;
export const askmeAnalystStreamPath = `${askmeAnalystPath}/stream`;

/** The server tries the AI twice at most, up to two minutes each, then runs the recipe. */
const ASKME_ANALYST_TIMEOUT_MS = 290_000;

type AskmeAnalystResponse = {
  question: string;
  college: CollegeId;
  answer: InsightAnswer | null;
  insight_draft: SavableInsight | null;
  not_an_insight: string | null;
  same_query_as: InsightRef | null;
  what_if: WhatIfChoice | null;
  model: string;
  model_label: string;
};

/** The answer as the answer block draws it (with the query that ran), and the insight to save, or why there's none. */
export type AskmeAnalystResult = {
  answer: Answer | null;
  draft: SavableInsight | null;
  notAnInsight: string | null;
  /** The Student Insight in use that already runs the draft's query: the draft can't be saved. */
  sameQueryAs: InsightRef | null;
  /** The question is a what-if: Askme What-If answers it, with these choices. */
  whatIf: WhatIfChoice | null;
  /** The model that wrote the recipe: the first one AI Settings allows, or the API's fallback. */
  modelLabel: string;
};

/** The published Student Insight the question sounds like, by its keywords as Askme matches: no AI, no cost. */
export async function findSimilar(question: string): Promise<InsightRef | null> {
  const reply = await apiRequest<{ similar: InsightRef | null }>(askmeAnalystSimilarPath, {
    method: "POST",
    json: { question },
    cache: "no-store",
  });
  return reply.similar;
}

/** One line of the stream: a step starting, then the answer, or why there's none. */
type StreamLine =
  | { type: "step"; step: AskmeStep; attempt: number }
  | { type: "complete"; result: AskmeAnalystResponse }
  | { type: "error"; status: number; message: string; reason?: AiUnavailable };

const isLast = (line: unknown) => {
  const type = (line as StreamLine | null)?.type;
  return type === "complete" || type === "error";
};

/** The answer, with each step the server starts (writing, running, checking; again on a retry) as it starts. */
export async function askAnalyst(
  question: string,
  college: CollegeId,
  onStep: (step: AskmeStep, attempt: number) => void,
): Promise<AskmeAnalystResult> {
  let last: StreamLine | null = null;
  await apiNdjsonStream(askmeAnalystStreamPath, {
    method: "POST",
    json: { question, college },
    timeoutMs: ASKME_ANALYST_TIMEOUT_MS,
    isTerminalRecord: isLast,
    onRecord: (record) => {
      const line = record as StreamLine;
      if (line.type === "step") onStep(line.step, line.attempt);
      else last = line;
    },
  });
  const end = last as StreamLine | null;
  if (end?.type === "error") {
    // As a refused request's body, so unavailableReason reads it the same way.
    throw new ApiError(end.message, end.status, end.reason && { error: { code: end.reason } });
  }
  if (end?.type !== "complete") throw new ApiError("Askme Analyst stopped before it answered. Try again.", 0);
  const reply = end.result;
  return {
    answer: reply.answer && toAnswer(newQuestion(reply.question, reply.college), reply.answer),
    draft: reply.insight_draft,
    notAnInsight: reply.not_an_insight,
    sameQueryAs: reply.same_query_as,
    whatIf: reply.what_if,
    modelLabel: reply.model_label,
  };
}
