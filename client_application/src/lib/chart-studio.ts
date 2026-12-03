/**
 * Chart Studio: the chart being built, as the server takes it, and how its values read. The server writes the SQL
 * and says which kinds fit (POST /charts/query); this only looks up the catalog it sent (GET /charts/options).
 */

import { type ChartSpec, emptySpec } from "@/content/chart-studio";
import type {
  ChartKind,
  ChartOptions,
  ChartRequestSpec,
  CollegeId,
  GroupingOption,
  MeasureOption,
} from "@/services/charts";

export function findMeasure(options: ChartOptions, id: string): MeasureOption | undefined {
  return options.measures.find((measure) => measure.id === id);
}

export function findGrouping(options: ChartOptions, id: string | null): GroupingOption | undefined {
  return options.groupings.find((grouping) => grouping.id === id);
}

/** The spec as the server takes it, or null until it has a measure and something across the chart. */
export function toRequestSpec(spec: ChartSpec): ChartRequestSpec | null {
  if (!spec.across || spec.measures.length === 0) return null;
  return { intent: spec.intent, measures: spec.measures, across: spec.across, split_by: spec.splitBy };
}

/** A chart kept as an insight's strategy: the request, and the kind picked (empty: the recommended one). */
export type SavedChartSpec = ChartRequestSpec & { kind: ChartKind | null };

export function toSavedSpec(spec: ChartSpec): SavedChartSpec | null {
  const request = toRequestSpec(spec);
  return request && { ...request, kind: spec.kind };
}

/** An insight's strategy back in Chart Studio's boxes, for a college. */
export function fromSavedSpec(saved: SavedChartSpec, college: CollegeId): ChartSpec {
  return {
    ...emptySpec,
    intent: saved.intent,
    measures: saved.measures,
    across: saved.across,
    splitBy: saved.split_by,
    kind: saved.kind,
    college,
  };
}

/** The kind picked, if it still fits; otherwise the recommended one. */
export function pickKind(picked: ChartKind | null, available: ChartKind[]): ChartKind {
  return picked && available.includes(picked) ? picked : (available[0] ?? "columns");
}

export function formatValue(value: unknown, unit: "%" | "students"): string {
  if (typeof value !== "number") return "Too few";
  return unit === "%" ? `${value}%` : `${value.toLocaleString()} students`;
}
