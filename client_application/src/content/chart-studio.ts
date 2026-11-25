/**
 * Chart Studio (Analyst Workspace): the chart being built, and starting points. What a chart can be built from (its
 * measures, groupings, colleges and chart kinds) is the server's catalog (GET /charts/options).
 */

import { STARTING_COLLEGE } from "@/content/colleges";
import type { ChartKind, CollegeId, Intent } from "@/services/charts";

/** The chart being built: what it should show, its measures, what runs across it, a split, the college and kind. */
export type ChartSpec = {
  intent: Intent | null;
  measures: string[];
  across: string | null;
  splitBy: string | null;
  college: CollegeId;
  kind: ChartKind | null;
};

export const emptySpec: ChartSpec = {
  intent: null,
  measures: [],
  across: null,
  splitBy: null,
  college: STARTING_COLLEGE,
  kind: null,
};

/** Starting points, one click each. */
export const starterCharts: { label: string; spec: ChartSpec }[] = [
  {
    label: "Retention by cohort year",
    spec: { ...emptySpec, measures: ["retention", "persistence"], across: "cohort_year" },
  },
  {
    label: "Gateway math by gender",
    spec: { ...emptySpec, measures: ["gateway_math"], across: "cohort_year", splitBy: "gender" },
  },
  {
    label: "Gateway courses, new and transfer",
    spec: { ...emptySpec, measures: ["gateway_math", "gateway_english"], across: "enrollment_type" },
  },
  {
    label: "Credit completion by race and ethnicity",
    spec: { ...emptySpec, measures: ["credit_completion"], across: "race_ethnicity", kind: "bars" },
  },
  { label: "Students by gender", spec: { ...emptySpec, intent: "parts", measures: ["share"], across: "gender" } },
  {
    label: "Gender mix over time",
    spec: {
      ...emptySpec,
      intent: "trend",
      measures: ["share"],
      across: "cohort_year",
      splitBy: "gender",
      kind: "stacked",
    },
  },
];
