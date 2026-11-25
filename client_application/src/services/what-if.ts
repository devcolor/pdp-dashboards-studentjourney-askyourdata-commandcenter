/**
 * Askme What-If: an outcome's measured gap across a lever, from the college's latest data. Askme What-If, given per
 * person, reads a question into the same choices; the numbers still come from the database.
 */

import { apiRequest } from "@/lib/api-client";
import type { InsightRef } from "@/lib/insight-builder";
import type { CollegeId } from "@/services/charts";
import { askmeWithAiPath } from "@/services/askme-with-ai";
import type { SavableInsight } from "@/services/insight-library";

const whatIfPath = `${askmeWithAiPath}/what-if`;
export const whatIfOptionsPath = `${whatIfPath}/options`;
export const whatIfMeasurePath = `${whatIfPath}/measure`;
export const whatIfUnderstandPath = `${whatIfPath}/understand`;
export const whatIfInsightDraftPath = `${whatIfPath}/insight-draft`;

type WhatIfOutcome = { id: string; label: string; definition: string };
/** `group` is the group students move into, e.g. "Completed"; `action` finishes "What if more students …?". */
type WhatIfLever = {
  id: string;
  label: string;
  group: string;
  action: string;
  note: string | null;
  /** What Askme Planner counts for it, e.g. "tutoring sessions"; empty for none. */
  plans: string | null;
};
export type WhatIfOptions = { outcomes: WhatIfOutcome[]; levers: WhatIfLever[]; min_group_size: number };

export type WhatIfRequest = {
  college: CollegeId;
  outcome: string;
  lever: string;
  /** How many cohorts, up to the latest, to combine. */
  cohorts: number;
};

/** Rates here are 0 to 1. */
export type WhatIfRange = { value: number; low: number; high: number };
export type WhatIfGroup = { label: string; students: number; reached: number; rate: number };

/** Askme Planner: the work each student in the lever's group took, in the same cohorts. */
export type WhatIfPlan = {
  /** e.g. "tutoring sessions". */
  unit: string;
  /** e.g. "sessions each". */
  each: string;
  /** The students it's measured from. */
  students: number;
  /** Empty when too few students are measured to say. */
  per_student: number | null;
  sql: string;
};

export type WhatIfAnswer = {
  college: CollegeId;
  outcome: WhatIfOutcome;
  lever: WhatIfLever;
  cohort_year: number;
  first_cohort_year: number;
  cohort_years: number[];
  did: WhatIfGroup;
  didnt: WhatIfGroup;
  /** Left out: the data doesn't say which group they're in. */
  unknown_students: number;
  /** Everyone's rate today. */
  rate: number;
  gap: WhatIfRange;
  /** The gap's whole range is above or below 0; if not, it could go either way. */
  clear_gap: boolean;
  /** The change in rate for each student moved. */
  per_student: WhatIfRange;
  /** Empty for a lever Askme Planner doesn't count. */
  plan: WhatIfPlan | null;
  sql: string;
  measured_ms: number;
};

export function fetchWhatIfOptions(): Promise<WhatIfOptions> {
  return apiRequest(whatIfOptionsPath);
}

/** The server measures the gap on the latest data, with no AI; the page estimates from it as the slider moves. */
export function measureWhatIf(request: WhatIfRequest): Promise<WhatIfAnswer> {
  return apiRequest(whatIfMeasurePath, { method: "POST", json: request, cache: "no-store" });
}

/** The gap as a Student Insight (the outcome across cohort years, split by the lever); `same_query_as` already shows it. */
export type WhatIfDraft = { insight_draft: SavableInsight; same_query_as: InsightRef | null };

/** The what-if's gap as a Student Insight draft, for every college. Nothing is saved until POST /insights. */
export function draftWhatIfInsight(outcome: string, lever: string): Promise<WhatIfDraft> {
  return apiRequest(whatIfInsightDraftPath, { method: "POST", json: { outcome, lever }, cache: "no-store" });
}

/** A what-if as the page's choices: an outcome ("" when none was named), a lever, and maybe how many students. */
export type WhatIfChoice = { outcome: string; lever: string; students: number | null };

/** Where an answer starts, from a question: the students it named, a rate to reach (0 to 1), or work on offer. */
export type WhatIfStart = { students: number | null; goal: number | null; work: number | null };

/** A question read into the page's choices; `not_answerable` says why when no outcome and lever fit. */
export type WhatIfUnderstood = WhatIfStart & {
  question: string;
  outcome: string | null;
  lever: string | null;
  not_answerable: string | null;
  model: string;
  model_label: string;
  /** The models tried first that AI Settings doesn't allow, by label. */
  skipped_models: string[];
};

/** The AI reads the question into an outcome, a lever and maybe a number of students; only the question is sent. */
export function understandWhatIf(question: string, college: CollegeId): Promise<WhatIfUnderstood> {
  return apiRequest(whatIfUnderstandPath, { method: "POST", json: { question, college }, cache: "no-store" });
}
