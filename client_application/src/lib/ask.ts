/** Askme's shapes: a question asked, its answer, the conversation, and where answers open. */

import { readLocalStorage, writeLocalStorage } from "@/lib/local-store";
import { routes } from "@/lib/routes";
import type { ChartResult, CollegeId } from "@/services/charts";
import type { SavedInsightMatch } from "@/services/ask";

/**
 * A question someone asked, for one college. Only the question is kept, never its numbers: opening it again asks
 * the server, so it always shows the latest data.
 */
export type AskedQuestion = { id: string; question: string; college: CollegeId; askedAt: number };

/**
 * One answer block, as in Example College A's first brief: a chart, a short takeaway, the fields used and the query.
 */
export type Answer = AskedQuestion & {
  /** Empty when it couldn't be answered (`needsAttention` says why). */
  chart: ChartResult | null;
  bullets: string[];
  needsAttention: string | null;
  /** When the data behind it was last updated (epoch ms); empty when unknown. */
  dataUpdatedAt: number | null;
  /** A published insight, or Askme Analyst's answer. */
  source: "insight" | "ai";
  match?: SavedInsightMatch;
};

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | {
      id: string;
      role: "assistant";
      text: string;
      answerId?: string;
      answerHref?: string;
      suggestions?: { id: string; question: string }[];
      /** The question no Student Insight answers, for Askme Analyst to take on. */
      unanswered?: string;
    };

/** No single Student Insight answers `question`: the ones it might mean, or, when none fits, it's left unanswered. */
export function buildMatchMessage(match: SavedInsightMatch, question: string): ChatMessage {
  return {
    id: createChatMessageId(),
    role: "assistant",
    text: match.message,
    suggestions:
      match.status === "ambiguous" ? match.candidates.map(({ id, question }) => ({ id, question })) : undefined,
    unanswered: match.status === "unmatched" ? question : undefined,
  };
}

/** Askme Analyst with this question already typed in, ready to ask. */
export function askmeAnalystHref(question: string): string {
  return `${routes.askmeWithAi}?question=${encodeURIComponent(question)}`;
}

/** Where an asked question opens on the canvas: /ask?answer=<id>. */
export function getAnswerHref(questionId: string): string {
  return `${routes.askme}?answer=${questionId}`;
}

/** The question the canvas shows: the one named in ?answer=. */
export function findAskedQuestion(questions: AskedQuestion[], questionId: string | null): AskedQuestion | undefined {
  return questionId ? questions.find((question) => question.id === questionId) : undefined;
}

function createChatMessageId(): string {
  return crypto.randomUUID();
}

export function buildQuestionMessage(question: string): ChatMessage {
  return { id: createChatMessageId(), role: "user", text: question };
}

/** Ask's reply: the answer's first takeaway, or where to find what it can answer. */
export function buildReplyMessage(answer: Answer | null): ChatMessage {
  if (!answer)
    return {
      id: createChatMessageId(),
      role: "assistant",
      text: "I can't answer that one yet. The questions I can answer from the data today are in Askme › Top Student Insights.",
    };
  const takeaway = answer.needsAttention
    ? "That question's saved insight needs an analyst's attention, so I can't answer it right now."
    : (answer.bullets[0] ?? "Open the saved insight to see its answer.");
  const text =
    answer.match?.method === "ai" || answer.match?.method === "keywords"
      ? `${answer.match.message} ${takeaway}`
      : takeaway;
  return {
    id: createChatMessageId(),
    role: "assistant",
    text,
    answerId: answer.id,
    answerHref: getAnswerHref(answer.id),
  };
}

/** Askme's reply when the data couldn't be reached, with why. */
export function buildErrorMessage(reason: string): ChatMessage {
  return {
    id: createChatMessageId(),
    role: "assistant",
    text: `I couldn't get that answer from the data just now: ${reason}`,
  };
}

const ASK_PANEL_WIDTH_STORAGE_KEY = "pdp.ask.width";
/** The docked Ask panel's width in pixels: its default, and the narrowest it can be dragged. */
const ASK_PANEL_DEFAULT_WIDTH = 400;
export const ASK_PANEL_MIN_WIDTH = 320;

export function readAskPanelWidth(): number {
  return readLocalStorage(ASK_PANEL_WIDTH_STORAGE_KEY, ASK_PANEL_DEFAULT_WIDTH);
}

export function saveAskPanelWidth(widthInPixels: number): void {
  writeLocalStorage(ASK_PANEL_WIDTH_STORAGE_KEY, Math.round(widthInPixels));
}

const SEARCH_PARAM = "search";

/** Askme › Top Student Insights with this searched: where Askme Analyst opens a published insight to read. */
export function studentInsightsHref(search: string): string {
  return `${routes.askmeTopInsights}?${new URLSearchParams({ [SEARCH_PARAM]: search })}`;
}

/** What a link to Student Insights asks it to search for, or "" when it asks for nothing. */
export function searchFromLink(params: URLSearchParams): string {
  return params.get(SEARCH_PARAM) ?? "";
}
