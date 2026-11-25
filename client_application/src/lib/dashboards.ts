/**
 * Dashboards as the API sends them: stat tiles, then panels (a trend, bars, columns, a pie or progress to target).
 * Mirrors server_application/app/schemas/dashboard.py.
 */

import type { BarListItem, ChartRow, ChartSeries, PieSlice, TrendFigure } from "@/lib/charts";

export type DashboardName =
  | "student-support"
  | "student-support-credit-completion"
  | "student-support-gateway-courses"
  | "leadership"
  | "leadership-persistence-retention"
  | "leadership-time-to-completion"
  | "student-profile"
  | "momentum-metrics"
  | "student-journey-tutoring"
  | "student-journey-orientation"
  | "student-journey-attendance"
  | "student-journey-activities";

export type DashboardStat = {
  /** E.g. "76%", or "10 or fewer students" when hidden. */
  value: string;
  label: string;
  detail: string;
  /** The students the value rests on. */
  student_count?: number | null;
  /** Left out of a shared page: too few students, so no number and no detail. */
  hidden?: boolean;
};

export type BreakdownItem = {
  label: string;
  /** Null only when hidden. */
  value: number | null;
  /** E.g. "64%", or "10 or fewer students" when hidden. */
  display: string;
  student_count: number | null;
  /** Too few students to read much into. */
  small_group: boolean;
  /** Left out of a shared page: too few students, so no value and no count. */
  hidden?: boolean;
  /** A pie's color: stays with the group when filters drop others. */
  slot: number;
};

/** A column or trend point left out of a shared page: its row's x value, e.g. a cohort, and its series. */
type HiddenCell = { category: string; series: string };

/** What every panel has. `wide` takes the full width instead of half. */
type PanelBase = { title: string; caption: string | null; wide: boolean; empty_message: string | null };

export type TrendPanel = PanelBase & {
  kind: "trend";
  x_key: string;
  series: ChartSeries[];
  rows: ChartRow[];
  /** Students behind each point: one per row, by series key. */
  student_counts?: Record<string, number>[];
  /** Points left out of a shared page: each a gap in its line, which the caption names. */
  hidden?: HiddenCell[];
  /** A strategic-plan target, drawn as a line. */
  target: number | null;
};

type BarsPanel = PanelBase & { kind: "bars"; items: BreakdownItem[]; max_value: number };

type StudentGroup = { label: string; items: BreakdownItem[] };

export type GroupedBarsPanel = PanelBase & {
  kind: "grouped_bars";
  groups: StudentGroup[];
  max_value: number;
  /** All students in this view: null on a shared page when it rests on 10 or fewer. */
  reference: number | null;
  reference_display: string | null;
  /** The students the reference rests on. */
  reference_student_count?: number | null;
};

type ColumnsPanel = PanelBase & {
  kind: "columns";
  x_key: string;
  series: ChartSeries[];
  rows: ChartRow[];
  /** A key in each row whose words the tooltip adds, e.g. how many a column counts. */
  detail_key: string | null;
  /** Students behind each column: one per row, by series key. */
  student_counts?: Record<string, number>[];
  /** Columns left out of a shared page; its caption names them. */
  hidden?: HiddenCell[];
};

type PiePanel = PanelBase & { kind: "pie"; items: BreakdownItem[] };

export type ProgressItem = {
  label: string;
  /** Null only when hidden. */
  value: number | null;
  /** E.g. "64%", or "10 or fewer students" when hidden. */
  display: string;
  student_count?: number | null;
  /** Left out of a shared page: too few students, so no value and no count. */
  hidden?: boolean;
  target: number | null;
  target_display: string | null;
  /** All organizations together. */
  benchmark: number | null;
  benchmark_display: string | null;
};

type ProgressPanel = PanelBase & {
  kind: "progress";
  items: ProgressItem[];
  /** Whether each gauge names its target, benchmark and gap below it. */
  show_target_line: boolean;
};

export type DashboardPanel = TrendPanel | BarsPanel | GroupedBarsPanel | ColumnsPanel | PiePanel | ProgressPanel;

export type Dashboard = {
  name: DashboardName;
  student_count: number;
  /** Cautions shown above the dashboard, e.g. a small group. */
  notes: string[];
  stats: DashboardStat[];
  panels: DashboardPanel[];
};

const SMALL_GROUP_NOTE = "few students";

/** Breakdown items as bars, noting the groups too small to read much into. */
export function toBarListItems(items: BreakdownItem[]): BarListItem[] {
  return items.map((item) => ({
    label: item.label,
    value: item.value,
    display: item.display,
    note: item.small_group ? SMALL_GROUP_NOTE : undefined,
  }));
}

/** Breakdown items as pie slices, each keeping its color. */
export function toPieSlices(items: BreakdownItem[]): PieSlice[] {
  return items.map((item) => ({
    label: item.label,
    value: item.value ?? 0, // a hidden group has no slice
    display: item.display,
    slot: item.slot,
    note: item.small_group ? SMALL_GROUP_NOTE : undefined,
  }));
}

/** A panel with nothing to draw, because no students match the filters. */
export function isPanelEmpty(panel: DashboardPanel): boolean {
  if (panel.kind === "trend" || panel.kind === "columns") return panel.rows.length === 0;
  if (panel.kind === "grouped_bars") return panel.groups.length === 0;
  return panel.items.length === 0;
}

/** The words a column's tooltip adds from its row, such as how many it counts, or none. */
export function describeColumnDetail(row: ChartRow | undefined, detailKey: string | null | undefined): string | null {
  if (!row || !detailKey) return null;
  const detail = row[detailKey];
  return typeof detail === "string" && detail ? detail : null;
}

/** A trend panel from the API as the figure TrendFigure draws. */
export function toTrendFigure(panel: TrendPanel): TrendFigure {
  return {
    rows: panel.rows,
    xKey: panel.x_key,
    series: panel.series,
    caption: panel.caption ?? undefined,
    target: panel.target ?? undefined,
  };
}

/** Where a value sits on a 0–100 gauge, as a CSS percent. */
export function toGaugePosition(value: number | null): string {
  if (value === null) return "0%";
  return `${Math.min(Math.max(value, 0), 100)}%`;
}

/** "12 points to target", "Target reached", or nothing when there's no target. */
function describeTargetGap(item: ProgressItem): string | null {
  if (item.target === null || item.value === null) return null;
  if (hasReachedTarget(item)) return "Target reached";
  return `${Math.round(item.target - item.value)} points to target`;
}

type TargetLinePart = { text: string; stressed: boolean };

/**
 * The line under a gauge, piece by piece: its target, the benchmark, the gap (stressed), or that there's no target
 * yet. Empty when the panel leaves the line out.
 */
export function describeTargetLine(item: ProgressItem, showTargetLine = true): TargetLinePart[] {
  if (!showTargetLine) return [];
  const gap = describeTargetGap(item);
  return [
    item.target_display && { text: `Target ${item.target_display}`, stressed: false },
    item.benchmark_display && { text: `All organizations ${item.benchmark_display}`, stressed: false },
    gap && { text: gap, stressed: true },
    !item.target_display && !item.benchmark_display && { text: "No target set yet", stressed: false },
  ].filter((part): part is TargetLinePart => !!part);
}

export function hasReachedTarget(item: ProgressItem): boolean {
  return item.target !== null && item.value !== null && item.value >= item.target;
}
