import type { ChartOptions } from "@/services/charts";

/** A small set of Chart Studio options for tests. */
export const testChartOptions: ChartOptions = {
  measures: [{ id: "retention", label: "Retention", definition: "", kind: "rate" }],
  groupings: [
    { id: "cohort_year", label: "Cohort year", is_time: true, note: null },
    { id: "gender", label: "Gender", is_time: false, note: null },
  ],
  colleges: [
    { id: "EXAMPLE_B", label: "Turtle Mountain" },
    { id: "EXAMPLE_A", label: "Example College A" },
  ],
  chart_kinds: [{ id: "line", label: "Line", good_for: "change over time" }],
  intents: [{ id: "trend", label: "Change over time", example: "Is retention improving?", kinds: ["line"] }],
  min_group_size: 10,
  max_series: 3,
  max_pie_slices: 6,
};
