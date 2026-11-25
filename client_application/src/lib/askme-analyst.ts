/** Askme Analyst: its insight draft in plain words, and the steps it shows while it works. */

import type { AiUnavailable } from "@/lib/ai-unavailable";
import { findGrouping, findMeasure } from "@/lib/chart-studio";
import type { ChartKind, ChartOptions } from "@/services/charts";
import type { InsightDefinition } from "@/services/insight-library";

/**
 * How the draft answers, in plain words: Chart Studio's measures and groupings by name, or "Custom query" when the AI
 * wrote its own SQL because no Chart Studio chart fits.
 */
export function describeRecipe(definition: InsightDefinition, options: ChartOptions): string {
  const { chart, sql } = definition;
  if (!chart) return sql ? `Custom query, drawn as ${sql.kind}` : "No chart";
  const measures = chart.measures.map((id) => findMeasure(options, id)?.label ?? id).join(", ");
  const across = findGrouping(options, chart.across)?.label ?? chart.across;
  const split = chart.split_by && ` split by ${findGrouping(options, chart.split_by)?.label ?? chart.split_by}`;
  return `Chart Studio: ${measures} across ${across}${split || ""}`;
}

/** The recipe drawn as the kind picked on the answer: its chart's kind, or its own SQL's. */
export function withKind(definition: InsightDefinition, kind: ChartKind): InsightDefinition {
  const { chart, sql } = definition;
  return { ...definition, chart: chart && { ...chart, kind }, sql: sql && { ...sql, kind } };
}

// The steps Askme Analyst shows while it works: the server sends writing, running and checking as each starts.

/** A step the server reports; the page adds the first, checking Student Insights, itself. */
export type AskmeStep = "writing" | "running" | "checking";
export type ProgressStep = "insights" | AskmeStep;

export const PROGRESS_STEPS: readonly ProgressStep[] = ["insights", "writing", "running", "checking"];

/**
 * What each step says while it runs, and once it's done. A retry (try 2) rewrites the query to fix it; asked anyway,
 * the Student Insights did have one like it.
 */
export function describeStep(
  step: ProgressStep,
  attempt: number,
  askedAnyway = false,
): { doing: string; done: string } {
  switch (step) {
    case "insights":
      return {
        doing: "Checking our Student Insights",
        done: askedAnyway ? "Checked our Student Insights" : "Checked our Student Insights: nothing like this yet",
      };
    case "writing":
      return attempt > 1
        ? { doing: `Fixing the query (try ${attempt} of 2)`, done: "Fixed the query" }
        : { doing: "Writing the query with AI", done: "Wrote the query" };
    case "running":
      return { doing: "Running it on the latest data", done: "Ran it on the latest data" };
    case "checking":
      return { doing: "Checking the takeaway", done: "Checked the takeaway" };
  }
}

/** Beside "Askme with AI anyway" while AI can't be used, so the greyed-out button says why: only `ai_off` is the college's choice. */
export function needsAiNote(reason: AiUnavailable): string {
  switch (reason) {
    case "server_off":
      return "Needs AI, which is turned off on Braid's server.";
    case "ai_off":
      return "Needs AI, which is off for your college.";
    case "models_not_allowed":
      return "Needs AI, which AI Settings doesn't allow for Askme Analyst yet.";
    case "api_key":
      return "Needs AI, which isn't set up on this server yet.";
  }
}
