/**
 * Askme answers from published insights. /askme/ask may use AI to match a question to one, but never writes an
 * analysis of its own.
 */

import { apiRequest } from "@/lib/api-client";
import type { Answer, AskedQuestion } from "@/lib/ask";
import type { ChartResult, CollegeId } from "@/services/charts";

export const askmeInsightsPath = "/askme/insights";
export const askmePath = "/askme/ask";

/** A published insight, as Student Insights lists it. */
export type InsightSummary = { id: string; category: string; question: string; title: string };

export type SavedInsightMatch = {
  status: "matched" | "unmatched" | "ambiguous" | "unavailable" | "disabled";
  method: "exact" | "keywords" | "ai" | "none";
  message: string;
  candidates: InsightSummary[];
};

/** A normal matching outcome, not a transport error or a generated answer. */
export class SavedInsightMatchNotice extends Error {
  constructor(readonly match: SavedInsightMatch) {
    super(match.message);
    this.name = "SavedInsightMatchNotice";
  }
}

/**
 * An insight run for a college, as POST /askme/ask, Askme Analyst and the Student Insight Builder's preview return
 * it. Times are ISO strings.
 */
export type InsightAnswer = {
  chart: ChartResult | null;
  bullets: string[];
  needs_attention: string | null;
  data_updated_at: string | null;
  computed_at?: string | null;
  college?: CollegeId;
  /** A published insight, or Askme Analyst's answer. */
  source: "insight" | "ai";
};

/** Published insights, by category. */
export function fetchInsights(): Promise<InsightSummary[]> {
  return apiRequest(askmeInsightsPath);
}

/** A new question for a college, ready to ask. */
export function newQuestion(question: string, college: CollegeId): AskedQuestion {
  return { id: crypto.randomUUID(), question, college, askedAt: Date.now() };
}

/** The published insight that answers the question, or null when none does. */
export async function askQuestion(asked: AskedQuestion): Promise<Answer | null> {
  const { answer, match } = await apiRequest<{ answer: InsightAnswer | null; match?: SavedInsightMatch | null }>(
    askmePath,
    {
      method: "POST",
      json: { question: asked.question, college: asked.college },
      timeoutMs: 75_000,
    },
  );
  if (answer && answer.source !== "insight") throw new Error("Askme received a non-insight answer.");
  if (!answer && match) throw new SavedInsightMatchNotice(match);
  return answer && { ...toAnswer(asked, answer), match: match ?? undefined };
}

/** The server's answer to a question, as the answer block draws it. */
export function toAnswer(asked: AskedQuestion, answer: InsightAnswer): Answer {
  return {
    ...asked,
    college: answer.college ?? asked.college,
    chart: answer.chart,
    bullets: answer.bullets,
    needsAttention: answer.needs_attention,
    dataUpdatedAt: answer.data_updated_at ? Date.parse(answer.data_updated_at) : null,
    source: answer.source,
  };
}
