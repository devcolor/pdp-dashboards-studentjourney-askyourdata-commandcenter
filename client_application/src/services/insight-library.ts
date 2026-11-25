/**
 * The Student Insight Builder's endpoints: every insight and category, written, previewed, published and retired.
 */

import { apiRequest } from "@/lib/api-client";
import type { Answer } from "@/lib/ask";
import type { SavedChartSpec } from "@/lib/chart-studio";
import { newQuestion, toAnswer, type InsightAnswer } from "@/services/ask";
import type { ChartKind, CollegeId } from "@/services/charts";

/** Where a Student Insight is created; the rest of the builder's insight endpoints sit under it. */
export const insightsPath = "/insights";
const insightLibraryPath = `${insightsPath}/library`;
const insightCategoriesPath = "/insight-categories";

export type InsightStatus = "draft" | "published" | "retired";

/** A handwritten query an insight answers with, for what the chart boxes can't build. Kept as it is when edited. */
export type InsightSql = {
  sql_query: string;
  kind: ChartKind;
  x_label: string;
  value_label: string;
  unit: "%" | "students";
  fields: string[];
  notes: string[];
};

/** An insight's recipe: its words, and one way to answer (a strategy from the chart boxes, or its own SQL). */
export type InsightDefinition = {
  question: string;
  /** The chart's title, without the college: the server adds it. */
  title: string;
  /** Words that pick this insight when they appear in a question. */
  keywords: string[];
  /** Up to three sentences with {placeholders} the server fills from the rows. */
  bullets: string[];
  chart: SavedChartSpec | null;
  sql: InsightSql | null;
};

/** One insight, whatever its status. Times are ISO strings. */
export type InsightRecord = {
  id: string;
  category_id: string;
  category: string;
  status: InsightStatus;
  source: "analyst" | "ai";
  sort_order: number;
  definition: InsightDefinition;
  /** Why it can't be published as it is, such as a retired measure; empty when it can be. */
  needs_attention: string | null;
  created_by: string;
  updated_by: string;
  created_at: string;
  updated_at: string;
};

/**
 * Ready for POST /insights as it is, saved as a draft: from Askme Analyst (written by AI) or Askme What-If (built from
 * the chart catalog).
 */
export type SavableInsight = {
  category_id: string;
  /** The category's name, for showing it. */
  category: string;
  definition: InsightDefinition;
  source: InsightRecord["source"];
};

export type InsightCategory = { id: string; name: string; sort_order: number; insight_count: number };

/** What a change sends: only what changes. */
export type InsightChanges = {
  category_id?: string;
  definition?: InsightDefinition;
  status?: InsightStatus;
  /** Its place in its category, from 1. */
  position?: number;
  review_token?: string;
  acknowledge_duplicates?: boolean;
};

export function fetchInsightLibrary(): Promise<InsightRecord[]> {
  return apiRequest(insightLibraryPath, { cache: "no-store" });
}

export function fetchInsightCategories(): Promise<InsightCategory[]> {
  return apiRequest(insightCategoriesPath, { cache: "no-store" });
}

export function createInsightCategory(name: string): Promise<InsightCategory> {
  return apiRequest(insightCategoriesPath, { method: "POST", json: { name } });
}

/** What a category change sends: only what changes. */
export type CategoryChanges = {
  name?: string;
  /** Its place among the categories, from 1. */
  position?: number;
};

export function updateInsightCategory(id: string, changes: CategoryChanges): Promise<InsightCategory> {
  return apiRequest(`${insightCategoriesPath}/${id}`, { method: "PATCH", json: changes });
}

/** Only a category with nothing in it, retired insights included; the server refuses otherwise. */
export function deleteInsightCategory(id: string): Promise<void> {
  return apiRequest(`${insightCategoriesPath}/${id}`, { method: "DELETE" });
}

/** A new insight, saved as a draft; `source` says who wrote its recipe (Askme Analyst's is "ai"). */
export function createInsight(
  categoryId: string,
  definition: InsightDefinition,
  source: InsightRecord["source"] = "analyst",
): Promise<InsightRecord> {
  return apiRequest(insightsPath, { method: "POST", json: { category_id: categoryId, definition, source } });
}

/** Publishing runs it for every college first, so it can take a few seconds, and is refused if one can't answer. */
export function updateInsight(id: string, changes: InsightChanges): Promise<InsightRecord> {
  return apiRequest(`${insightsPath}/${id}`, { method: "PATCH", json: changes, timeoutMs: 30_000 });
}

/** One number a bullet can use, with what it reads as for the college now. */
export type ChartNumber = {
  /** What it's about: "The chart", a line, or two lines compared ("English minus Math"). */
  group: string;
  label: string;
  /** What a bullet holds for it, without braces: "latest:English". */
  token: string;
  /** "62%", "up 8 points", "2024". */
  text: string;
};

/** One bullet as written, and how it reads for the college now: filled in, a problem to fix, or left out. */
export type WrittenBullet = { template: string; text: string | null; problem: string | null; note: string | null };

/** The preview: the answer as Askme shows it, the numbers its chart offers, and how each bullet reads. */
export type InsightPreview = { answer: Answer; numbers: ChartNumber[]; writtenBullets: WrittenBullet[] };

type InsightPreviewResponse = InsightAnswer & { numbers: ChartNumber[]; written_bullets: WrittenBullet[] };

/** The recipe's answer for a college, as Askme would show it, saved nowhere. */
export async function previewInsight(definition: InsightDefinition, college: CollegeId): Promise<InsightPreview> {
  const preview = await apiRequest<InsightPreviewResponse>(`${insightsPath}/preview`, {
    method: "POST",
    json: { definition, college },
    cache: "no-store",
  });
  return {
    answer: toAnswer(newQuestion(definition.question, college), preview),
    numbers: preview.numbers,
    writtenBullets: preview.written_bullets,
  };
}
