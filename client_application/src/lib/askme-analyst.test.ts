import { describe, expect, test } from "bun:test";

import { describeRecipe, describeStep, needsAiNote, PROGRESS_STEPS, withKind } from "@/lib/askme-analyst";
import { testChartOptions as options } from "@/lib/test-chart-options";
import type { InsightDefinition } from "@/services/insight-library";

const words = {
  question: "Is retention improving?",
  title: "Retention",
  keywords: ["retention"],
  bullets: ["{latest}"],
};

describe("describeRecipe", () => {
  test("a Chart Studio chart is named by its measures and groupings", () => {
    const definition: InsightDefinition = {
      ...words,
      chart: { intent: "trend", measures: ["retention"], across: "cohort_year", split_by: "gender", kind: "line" },
      sql: null,
    };
    expect(describeRecipe(definition, options)).toBe("Chart Studio: Retention across Cohort year split by Gender");
  });

  test("the AI's own SQL is a custom query", () => {
    const definition: InsightDefinition = {
      ...words,
      chart: null,
      sql: { sql_query: "SELECT 1", kind: "bars", x_label: "x", value_label: "v", unit: "%", fields: [], notes: [] },
    };
    expect(describeRecipe(definition, options)).toBe("Custom query, drawn as bars");
  });
});

describe("withKind", () => {
  test("sets the kind on the chart, or on its own SQL", () => {
    const chart = {
      intent: "trend" as const,
      measures: ["retention"],
      across: "cohort_year",
      split_by: null,
      kind: null,
    };
    expect(withKind({ ...words, chart, sql: null }, "columns").chart?.kind).toBe("columns");
    const sql = {
      sql_query: "SELECT 1",
      kind: "bars" as const,
      x_label: "x",
      value_label: "v",
      unit: "%" as const,
      fields: [],
      notes: [],
    };
    const drawn = withKind({ ...words, chart: null, sql }, "line");
    expect(drawn).toMatchObject({ chart: null, sql: { kind: "line" } });
  });
});

describe("progress steps", () => {
  test("four steps, in order", () => {
    expect(PROGRESS_STEPS).toEqual(["insights", "writing", "running", "checking"]);
  });

  test("asked anyway, the first step says so", () => {
    expect(describeStep("insights", 1).done).toContain("nothing like this yet");
    expect(describeStep("insights", 1, true).done).toBe("Checked our Student Insights");
  });

  test("a retry says it's fixing the query, and which try", () => {
    expect(describeStep("writing", 1).doing).toBe("Writing the query with AI");
    expect(describeStep("writing", 2).doing).toBe("Fixing the query (try 2 of 2)");
  });
});

describe("needsAiNote", () => {
  test("only AI off blames the college's choice", () => {
    expect(needsAiNote("ai_off")).toContain("off for your college");
    expect(needsAiNote("server_off")).toContain("turned off on Braid's server");
    expect(needsAiNote("models_not_allowed")).not.toContain("your college");
    expect(needsAiNote("api_key")).toContain("isn't set up on this server");
  });
});
