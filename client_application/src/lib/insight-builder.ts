/**
 * The Student Insight Builder: an insight being written, the recipe it saves as, and which insights a filter shows. The server
 * offers the numbers a bullet can use, fills them in and checks recipes (app/services/insights.py).
 */

import { type ChartSpec, emptySpec } from "@/content/chart-studio";
import { findGrouping, findMeasure, fromSavedSpec, type SavedChartSpec, toSavedSpec } from "@/lib/chart-studio";
import { ApiError } from "@/lib/api-client";
import { sectionTabHref } from "@/lib/sections";
import type { ChartKind, ChartOptions, ChartResult, CollegeId } from "@/services/charts";
import type { InsightDefinition, InsightRecord, InsightSql, InsightStatus } from "@/services/insight-library";

/** An answer has at most this many bullets, so it stays quick to read (as the server checks). */
export const MAX_BULLETS = 3;

/** An insight as it's being written. `id` is empty until it's first saved. */
export type InsightDraft = {
  id: string | null;
  status: InsightStatus | null;
  categoryId: string | null;
  question: string;
  title: string;
  keywords: string[];
  bullets: string[];
  /** The chart boxes, with the college the preview runs for. */
  chart: ChartSpec;
  /** Its own SQL; when there's one, the chart boxes aren't used. */
  sql: InsightSql | null;
};

/** What stands for the college's code in an insight's own SQL: the server fills it in when it runs. */
export const COLLEGE_PLACEHOLDER = "{college}";

// What SQL doesn't run: a comment, quoted text or a quoted name, and $tag$ text $tag$. As the server's (schemas/insight.py).
const NOT_RUN = /--[^\n]*|\/\*[\s\S]*?\*\/|'(?:[^']|'')*'|"(?:[^"]|"")*"|(\$[A-Za-z_]*\$)[\s\S]*?\1/g;

/** The server refuses SQL without it in the query itself (SqlChart), so each college sees only its own rows. */
export function hasCollegePlaceholder(sqlQuery: string): boolean {
  return sqlQuery.replace(NOT_RUN, " ").includes(COLLEGE_PLACEHOLDER);
}

/**
 * An insight's own SQL started from a chart the server built from the boxes: its query with the college's code put
 * back as {college}, drawn as the kind picked.
 */
export function sqlFromChart(chart: ChartResult, college: CollegeId, kind: ChartKind): InsightSql {
  return {
    sql_query: chart.sql.replaceAll(`'${college}'`, COLLEGE_PLACEHOLDER),
    kind,
    x_label: chart.x_label,
    value_label: chart.series[0] ?? "Value",
    unit: chart.unit,
    fields: chart.fields,
    notes: chart.notes,
  };
}

export function blankDraft(college: CollegeId): InsightDraft {
  return {
    id: null,
    status: null,
    categoryId: null,
    question: "",
    title: "",
    keywords: [],
    bullets: [""],
    chart: { ...emptySpec, college },
    sql: null,
  };
}

export function draftFrom(record: InsightRecord, college: CollegeId): InsightDraft {
  const { definition } = record;
  return {
    id: record.id,
    status: record.status,
    categoryId: record.category_id,
    question: definition.question,
    title: definition.title,
    keywords: definition.keywords,
    bullets: definition.bullets.length > 0 ? definition.bullets : [""],
    chart: definition.chart ? fromSavedSpec(definition.chart, college) : { ...emptySpec, college },
    sql: definition.sql,
  };
}

/**
 * The recipe as written so far, and what's still missing. The data comes first: it previews from its chart alone (the
 * server lets its words be empty then), and saves once it has its words and a bullet too.
 */
export function toDefinition(draft: InsightDraft): {
  /** What the preview runs: null until there's a chart. */
  previewDefinition: InsightDefinition | null;
  /** What saving sends: null until nothing is missing. */
  definition: InsightDefinition | null;
  missingToPreview: string | null;
  missingToSave: string | null;
} {
  const bullets = draft.bullets.map((bullet) => bullet.trim()).filter(Boolean);
  const chart = draft.sql ? null : toSavedSpec(draft.chart);
  const toPreview = draft.sql
    ? hasCollegePlaceholder(draft.sql.sql_query)
      ? []
      : [`SQL that contains ${COLLEGE_PLACEHOLDER}`]
    : chart
      ? []
      : ["a measure and a group for the chart"];
  const toSave = [
    ...toPreview,
    bullets.length === 0 && "a bullet",
    !draft.question.trim() && "the question",
    !draft.title.trim() && "the chart's title",
    draft.keywords.length === 0 && "a keyword",
  ].filter((item): item is string => Boolean(item));
  const previewDefinition: InsightDefinition | null =
    toPreview.length > 0
      ? null
      : {
          question: draft.question.trim(),
          title: draft.title.trim(),
          keywords: draft.keywords,
          bullets,
          chart,
          sql: draft.sql,
        };
  const say = (items: string[]) => (items.length > 0 ? `Still needed: ${listInWords(items)}.` : null);
  return {
    previewDefinition,
    definition: toSave.length > 0 ? null : previewDefinition,
    missingToPreview: say(toPreview),
    missingToSave: say(toSave),
  };
}

/** A new insight started from a question people asked, before it has a chart: the Builder says what to do next. */
export function answersAskedQuestion(draft: InsightDraft): boolean {
  return !draft.id && Boolean(draft.question) && !draft.sql && draft.chart.measures.length === 0;
}

/** The keyword a question people asked suggests: its own wording, so Askme picks the insight when it's asked again. */
function suggestedKeyword(question: string): string {
  return question
    .trim()
    .toLowerCase()
    .replace(/[?.!]+$/, "")
    .trim();
}

function listInWords(items: string[]): string {
  return items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
}

// From Chart Studio, Askme Analyst, and the questions people asked

const CHART_PARAM = "chart";
const QUESTION_PARAM = "question";
const DRAFT_PARAM = "draft";

export const INSIGHT_BUILDER_HREF = sectionTabHref("analyst-workspace", "insight-builder");

/**
 * The Student Insight Builder with a new insight started from this chart: Chart Studio's "Save as insight". No college:
 * the Builder works on the one chosen in the college selector, as Chart Studio does.
 */
export function newInsightHref(chart: SavedChartSpec): string {
  return `${INSIGHT_BUILDER_HREF}?${new URLSearchParams({ [CHART_PARAM]: JSON.stringify(chart) })}`;
}

/** The Student Insight Builder with a new insight started from a question people asked that nothing answered. */
export function answerQuestionHref(question: string): string {
  return `${INSIGHT_BUILDER_HREF}?${new URLSearchParams({ [QUESTION_PARAM]: question })}`;
}

const INSIGHT_PARAM = "insight";

/** The Student Insight Builder with this insight open to read or change: Askme Analyst's "sounds like". */
export function openInsightHref(id: string): string {
  return `${INSIGHT_BUILDER_HREF}?${new URLSearchParams({ [INSIGHT_PARAM]: id })}`;
}

/** The insight a link opens, by its id: read once, as the link leaves the address when it's opened. */
export function insightIdFromLink(params: Pick<URLSearchParams, "get">): string | null {
  return params.get(INSIGHT_PARAM);
}

/**
 * The Student Insight Builder with Askme Analyst's draft in it, not yet saved: its category, words, bullets and chart
 * (Chart Studio's boxes, or its own SQL), to change before saving.
 */
export function editDraftHref(categoryId: string, definition: InsightDefinition): string {
  const draft = JSON.stringify({ category_id: categoryId, definition });
  return `${INSIGHT_BUILDER_HREF}?${new URLSearchParams({ [DRAFT_PARAM]: draft })}`;
}

/**
 * The new insight a link starts: Askme Analyst's draft, a question people asked (its wording as the question and a
 * keyword), or Chart Studio's chart, for the college chosen in the college selector. Null when the URL has none of
 * them, or a chart the catalog can't build (a hand-edited link, or a measure retired since).
 */
export function draftFromLink(
  params: Pick<URLSearchParams, "get">,
  options: ChartOptions,
  college: CollegeId,
): InsightDraft | null {
  const draft = params.get(DRAFT_PARAM);
  if (draft) return draftFromDraftLink(draft, options, college);
  const question = params.get(QUESTION_PARAM)?.trim();
  if (question) return { ...blankDraft(college), question, keywords: [suggestedKeyword(question)] };
  const chart = chartBoxes(asChart(parseJson(params.get(CHART_PARAM))), options, college);
  return chart && { ...blankDraft(college), chart };
}

function draftFromDraftLink(text: string, options: ChartOptions, college: CollegeId): InsightDraft | null {
  const value = parseJson(text);
  const definition = value?.definition;
  const hasWords =
    typeof value?.category_id === "string" &&
    typeof definition?.question === "string" &&
    typeof definition.title === "string" &&
    isStringList(definition.keywords) &&
    isStringList(definition.bullets);
  if (!hasWords) return null;
  // The server checks the SQL when it previews and saves; here it only has to be there.
  const sql: InsightSql | null = typeof definition.sql?.sql_query === "string" ? definition.sql : null;
  const chart = sql ? null : chartBoxes(asChart(definition.chart), options, college);
  if (!sql && !chart) return null;
  return {
    ...blankDraft(college),
    categoryId: value.category_id,
    question: definition.question,
    title: definition.title,
    keywords: definition.keywords,
    bullets: definition.bullets.length > 0 ? definition.bullets : [""],
    chart: chart ?? { ...emptySpec, college },
    sql,
  };
}

/** A saved chart in the Builder's boxes, or null when the catalog can't build it. An unknown intent or kind falls back to the server's pick. */
function chartBoxes(chart: SavedChartSpec | null, options: ChartOptions, college: CollegeId): ChartSpec | null {
  if (!chart) return null;
  const known =
    chart.measures.every((id) => findMeasure(options, id)) &&
    [chart.across, chart.split_by].every((id) => id === null || findGrouping(options, id));
  if (!known) return null;
  const intent = options.intents.find((option) => option.id === chart.intent)?.id ?? null;
  const kind = options.chart_kinds.find((option) => option.id === chart.kind)?.id ?? null;
  return fromSavedSpec({ ...chart, intent, kind }, college);
}

/** A link's JSON as it parses: what's in it is checked field by field where it's read. */
function parseJson(text: string | null) {
  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return null; // not JSON: a hand-edited link
  }
}

function isStringList(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function asChart(value: ReturnType<typeof parseJson>): SavedChartSpec | null {
  const isChart =
    isStringList(value?.measures) &&
    value.measures.length > 0 &&
    typeof value.across === "string" &&
    (value.split_by === null || typeof value.split_by === "string");
  return isChart
    ? {
        intent: value.intent ?? null,
        measures: value.measures,
        across: value.across,
        split_by: value.split_by,
        kind: value.kind ?? null,
      }
    : null;
}

// The list

/** The place (from 1) an item at `index` takes when moved one step, or null at the end of the list it can't move past. */
export function stepPosition(index: number, count: number, step: -1 | 1): number | null {
  const next = index + step;
  return next < 0 || next >= count ? null : next + 1;
}

export type LibraryFilter = "all" | InsightStatus | "attention";

export const statusLabels: Record<InsightStatus, string> = {
  draft: "Draft",
  published: "Published",
  retired: "Retired",
};

/** A published Student Insight, by its question: one a question sounds like, or one a recipe's query repeats. */
export type InsightRef = { id: string; question: string };

/**
 * The insight a refused save repeats: no two insights in use run the same query, and the server's 409
 * (code "duplicate_query") names the one that does. Null for any other error.
 */
export function duplicateOf(error: unknown): InsightRef | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null;
  const body = error.body as { error?: { code?: string; details?: { insight_id: string; question: string }[] } };
  const same = body?.error?.code === "duplicate_query" ? body.error.details?.[0] : undefined;
  return same ? { id: same.insight_id, question: same.question } : null;
}

export function libraryFilters(records: InsightRecord[]): { id: LibraryFilter; label: string }[] {
  const needingAttention = records.filter((record) => record.needs_attention).length;
  return [
    { id: "all", label: "All" },
    { id: "published", label: "Published" },
    { id: "draft", label: "Drafts" },
    { id: "retired", label: "Retired" },
    { id: "attention", label: `Needs attention (${needingAttention})` },
  ];
}

export function matchesFilter(record: InsightRecord, filter: LibraryFilter): boolean {
  if (filter === "all") return true;
  if (filter === "attention") return record.needs_attention !== null;
  return record.status === filter;
}
