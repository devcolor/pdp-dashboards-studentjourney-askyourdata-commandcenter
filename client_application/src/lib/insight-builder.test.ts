import { describe, expect, test } from "bun:test";

import { emptySpec } from "@/content/chart-studio";
import { ApiError } from "@/lib/api-client";
import {
  answersAskedQuestion,
  blankDraft,
  draftFromLink,
  duplicateOf,
  editDraftHref,
  hasCollegePlaceholder,
  insightIdFromLink,
  openInsightHref,
  type InsightDraft,
  sqlFromChart,
  stepPosition,
  toDefinition,
} from "@/lib/insight-builder";
import { testChartOptions as options } from "@/lib/test-chart-options";
import type { ChartResult } from "@/services/charts";
import type { InsightSql } from "@/services/insight-library";

const sql: InsightSql = {
  sql_query: "SELECT x, value FROM t WHERE organization = {college}",
  kind: "line",
  x_label: "Term",
  value_label: "Retention",
  unit: "%",
  fields: ["Retention"],
  notes: [],
};

const written = (changes: Partial<InsightDraft>): InsightDraft => ({
  ...blankDraft("EXAMPLE_B"),
  question: "How is retention?",
  title: "Retention",
  keywords: ["retention"],
  bullets: ["It reached {latest}."],
  categoryId: "c1",
  ...changes,
});

const boxes = { ...emptySpec, measures: ["retention"], across: "cohort_year" };

describe("toDefinition", () => {
  test("a blank draft needs a chart before it can preview or save", () => {
    const result = toDefinition(blankDraft("EXAMPLE_B"));
    expect(result.previewDefinition).toBeNull();
    expect(result.definition).toBeNull();
    expect(result.missingToPreview).toBe("Still needed: a measure and a group for the chart.");
  });

  test("a chart alone previews, and still needs its words to save", () => {
    const result = toDefinition({ ...blankDraft("EXAMPLE_B"), chart: boxes });
    expect(result.previewDefinition?.chart).toMatchObject({ measures: ["retention"], across: "cohort_year" });
    expect(result.definition).toBeNull();
    expect(result.missingToSave).toBe("Still needed: a bullet, the question, the chart's title and a keyword.");
  });

  test("a finished draft saves, with its words trimmed and empty bullets dropped", () => {
    const result = toDefinition(
      written({ chart: boxes, question: "  How is retention?  ", bullets: ["  It reached {latest}.  ", " "] }),
    );
    expect(result.missingToSave).toBeNull();
    expect(result.definition).toMatchObject({
      question: "How is retention?",
      bullets: ["It reached {latest}."],
      sql: null,
    });
  });

  test("its own SQL is used instead of the boxes", () => {
    const result = toDefinition(written({ chart: boxes, sql }));
    expect(result.definition?.chart).toBeNull();
    expect(result.definition?.sql).toEqual(sql);
  });

  test("SQL without {college} can't preview or save, and says so", () => {
    const result = toDefinition(written({ sql: { ...sql, sql_query: "SELECT x, value FROM t" } }));
    expect(result.previewDefinition).toBeNull();
    expect(result.definition).toBeNull();
    expect(result.missingToPreview).toBe("Still needed: SQL that contains {college}.");
  });
});

describe("hasCollegePlaceholder", () => {
  // The same cases as the server's test_the_college_placeholder_must_be_in_the_query_not_in_a_comment_or_quotes.
  test.each([
    ["SELECT x, value FROM t WHERE organization = {college}", true],
    ["SELECT x, value FROM t WHERE organization = {college} -- only ours", true],
    ["SELECT x, value FROM t WHERE organization = '{college}'", false],
    ["SELECT x, value FROM t -- WHERE organization = {college}", false],
    ["SELECT x, value FROM t /* WHERE organization = {college} */", false],
    ["SELECT x, value FROM t /* it's */ WHERE organization = {college}", true],
    ["SELECT '{college}' AS x, 1 AS value FROM t", false],
    ["SELECT $q$ {college} $q$ AS x, 1 AS value FROM t", false],
    ["SELECT x, value FROM t WHERE organization = {college} AND note <> 'it''s'", true],
    ["SELECT x, value FROM t", false],
  ])("%s -> %p", (sql, names) => {
    expect(hasCollegePlaceholder(sql)).toBe(names);
  });
});

describe("sqlFromChart", () => {
  const chart: ChartResult = {
    title: "Retention",
    kind: "line",
    available_kinds: ["line", "columns"],
    unit: "%",
    x_label: "Cohort year",
    series: ["Retention"],
    rows: [],
    left_out_groups: [],
    hidden_count: 0,
    sql: "SELECT cohort_year AS x FROM ar_cohort_records WHERE organization = 'EXAMPLE_B' AND note = 'EXAMPLE_A'",
    notes: ["A note"],
    fields: ["Retention"],
  };

  test("puts {college} back for the college's code and keeps the kind picked", () => {
    const result = sqlFromChart(chart, "EXAMPLE_B", "columns");
    expect(result.sql_query).toBe(
      "SELECT cohort_year AS x FROM ar_cohort_records WHERE organization = {college} AND note = 'EXAMPLE_A'",
    );
    expect(result).toMatchObject({
      kind: "columns",
      x_label: "Cohort year",
      value_label: "Retention",
      unit: "%",
      fields: ["Retention"],
    });
    expect(hasCollegePlaceholder(result.sql_query)).toBe(true);
  });
});

describe("draftFromLink", () => {
  const link = (params: Record<string, string>) => new URLSearchParams(params);
  const chart = JSON.stringify({
    intent: "trend",
    measures: ["retention"],
    across: "cohort_year",
    split_by: null,
    kind: "line",
  });

  test("a question people asked becomes the question and a keyword", () => {
    const draft = draftFromLink(link({ question: "  Do students come back?  " }), options, "EXAMPLE_B");
    expect(draft).toMatchObject({ question: "Do students come back?", keywords: ["do students come back"] });
  });

  test("Chart Studio's chart fills the boxes, for the chosen college", () => {
    const draft = draftFromLink(link({ chart }), options, "EXAMPLE_A");
    expect(draft?.chart).toMatchObject({
      measures: ["retention"],
      across: "cohort_year",
      college: "EXAMPLE_A",
      intent: "trend",
      kind: "line",
    });
  });

  test("a link with neither, or a chart the catalog can't build, starts nothing", () => {
    expect(draftFromLink(link({}), options, "EXAMPLE_B")).toBeNull();
    expect(draftFromLink(link({ chart: chart.replace("retention", "retired") }), options, "EXAMPLE_B")).toBeNull();
    expect(draftFromLink(link({ chart: "{not json" }), options, "EXAMPLE_B")).toBeNull();
  });

  test("Askme Analyst's draft opens with its category, words and chart, for the chosen college", () => {
    const definition = {
      question: "Is retention improving?",
      title: "Retention",
      keywords: ["retention"],
      bullets: ["{latest}"],
      chart: {
        intent: "trend" as const,
        measures: ["retention"],
        across: "cohort_year",
        split_by: null,
        kind: "line" as const,
      },
      sql: null,
    };
    const href = editDraftHref("category-1", definition);
    const draft = draftFromLink(new URL(href, "http://x").searchParams, options, "EXAMPLE_A");
    expect(draft).toMatchObject({
      id: null,
      categoryId: "category-1",
      question: "Is retention improving?",
      bullets: ["{latest}"],
      sql: null,
    });
    expect(draft?.chart).toMatchObject({ measures: ["retention"], college: "EXAMPLE_A", kind: "line" });
  });

  test("Askme Analyst's draft with its own SQL keeps it as it is", () => {
    const sql = {
      sql_query: "SELECT 1 WHERE organization = {college}",
      kind: "bars" as const,
      x_label: "x",
      value_label: "v",
      unit: "%" as const,
      fields: [],
      notes: [],
    };
    const words = { question: "Q", title: "T", keywords: ["k"], bullets: [] };
    const draft = draftFromLink(
      new URL(editDraftHref("c", { ...words, chart: null, sql }), "http://x").searchParams,
      options,
      "EXAMPLE_B",
    );
    expect(draft).toMatchObject({ sql, bullets: [""] });
  });

  test("a draft without its words, or with neither chart nor SQL, starts nothing", () => {
    expect(
      draftFromLink(
        link({ draft: JSON.stringify({ category_id: "c", definition: { question: "Q" } }) }),
        options,
        "EXAMPLE_B",
      ),
    ).toBeNull();
    const noChart = { question: "Q", title: "T", keywords: [], bullets: [], chart: null, sql: null };
    expect(
      draftFromLink(link({ draft: JSON.stringify({ category_id: "c", definition: noChart }) }), options, "EXAMPLE_B"),
    ).toBeNull();
    expect(draftFromLink(link({ draft: "{not json" }), options, "EXAMPLE_B")).toBeNull();
  });

  test("an intent or kind the catalog doesn't have falls back to the server's pick", () => {
    const odd = JSON.stringify({
      intent: "nope",
      measures: ["retention"],
      across: "cohort_year",
      split_by: null,
      kind: "nope",
    });
    expect(draftFromLink(link({ chart: odd, college: "EXAMPLE_B" }), options, "EXAMPLE_B")?.chart).toMatchObject({
      intent: null,
      kind: null,
    });
  });
});

describe("answersAskedQuestion", () => {
  test("only a question people asked, before it has a chart", () => {
    const asked = { ...blankDraft("EXAMPLE_B"), question: "Do students come back?" };
    expect(answersAskedQuestion(asked)).toBe(true);
    expect(answersAskedQuestion({ ...asked, chart: { ...asked.chart, measures: ["retention"] } })).toBe(false);
    expect(answersAskedQuestion({ ...asked, id: "saved" })).toBe(false);
    expect(answersAskedQuestion(blankDraft("EXAMPLE_B"))).toBe(false);
  });
});

describe("openInsightHref", () => {
  test("opens the Builder with the insight's id, which the Builder reads back", () => {
    const href = openInsightHref("0192-abc");
    expect(href.startsWith("/analyst-workspace/insight-builder?")).toBe(true);
    expect(insightIdFromLink(new URL(href, "http://x").searchParams)).toBe("0192-abc");
    expect(insightIdFromLink(new URLSearchParams())).toBeNull();
  });
});

describe("stepPosition", () => {
  test("gives the place, from 1, an item takes when moved one step", () => {
    expect(stepPosition(1, 3, -1)).toBe(1);
    expect(stepPosition(1, 3, 1)).toBe(3);
  });

  test("is null at either end of the list", () => {
    expect(stepPosition(0, 3, -1)).toBeNull();
    expect(stepPosition(2, 3, 1)).toBeNull();
    expect(stepPosition(0, 1, 1)).toBeNull();
  });
});

describe("duplicateOf", () => {
  const body = (code: string) => ({
    error: { code, message: "…", details: [{ insight_id: "abc", question: "How is retention?" }] },
  });

  test("a refused duplicate names the insight that already runs the query", () => {
    expect(duplicateOf(new ApiError("…", 409, body("duplicate_query")))).toEqual({
      id: "abc",
      question: "How is retention?",
    });
  });

  test("any other error isn't a duplicate", () => {
    expect(duplicateOf(new ApiError("…", 409, body("conflict")))).toBeNull();
    expect(duplicateOf(new ApiError("…", 422, body("duplicate_query")))).toBeNull();
    expect(duplicateOf(new Error("…"))).toBeNull();
  });
});
