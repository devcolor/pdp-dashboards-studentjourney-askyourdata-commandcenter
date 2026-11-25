/** Charts the server writes: what a chart can be built from, and a chart built from a spec and run. */

import { apiRequest } from "@/lib/api-client";
import type { ChartPoint } from "@/lib/charts";

export const chartOptionsPath = "/charts/options";
export const chartQueryPath = "/charts/query";

export type ChartKind = "line" | "columns" | "stacked" | "bars" | "pie";
export type Intent = "trend" | "compare" | "rank" | "parts";
export type CollegeId = "EXAMPLE_B" | "EXAMPLE_A" | "MOCK";
type MeasureKind = "rate" | "count" | "share";

export type MeasureOption = { id: string; label: string; definition: string; kind: MeasureKind };
export type GroupingOption = { id: string; label: string; is_time: boolean; note: string | null };

/** Chart Studio's menus, from the server's catalog. Retired measures and groupings aren't in it. */
export type ChartOptions = {
  measures: MeasureOption[];
  groupings: GroupingOption[];
  colleges: { id: CollegeId; label: string }[];
  chart_kinds: { id: ChartKind; label: string; good_for: string }[];
  intents: { id: Intent; label: string; example: string; kinds: ChartKind[] }[];
  min_group_size: number;
  max_series: number;
  max_pie_slices: number;
};

/** What to draw, by catalog ids: the server writes the SQL from it. */
export type ChartRequestSpec = { intent: Intent | null; measures: string[]; across: string; split_by: string | null };

export type ChartResult = {
  title: string;
  kind: ChartKind;
  /** The kinds that fit, recommended first. */
  available_kinds: ChartKind[];
  unit: "%" | "students";
  x_label: string;
  series: string[];
  rows: ChartPoint[];
  /** Split groups beyond the largest shown. */
  left_out_groups: string[];
  /** Values left out: too few students behind them. */
  hidden_count: number;
  sql: string;
  /** What to know reading it: definitions, where data is from. */
  notes: string[];
  /** The data it reads, in plain words. */
  fields: string[];
};

export function fetchChartOptions(): Promise<ChartOptions> {
  return apiRequest(chartOptionsPath);
}

/** The server writes the chart's SQL, runs it read-only on the latest data, and returns its rows. */
export function runChart(spec: ChartRequestSpec, college: CollegeId): Promise<ChartResult> {
  return apiRequest(chartQueryPath, { method: "POST", json: { spec, college }, cache: "no-store" });
}
