import type { ChartConfig } from "@/components/ui/chart";

/** One line or bar series. Charts are black and white, so `dashed` tells the second one apart. */
export type ChartSeries = {
  key: string;
  label: string;
  dashed?: boolean;
};

/** Chart config for shadcn/ui charts with every series in the foreground color. */
export function monochromeChartConfig(series: ChartSeries[]): ChartConfig {
  return Object.fromEntries(series.map(({ key, label }) => [key, { label, color: "var(--foreground)" }]));
}

/** One row of chart data, e.g. { term: "Fall 23", english: 74, math: 58 }. null: no students to measure. */
export type ChartRow = Record<string, string | number | boolean | null>;

/** One value as the server returns charts and answers: an x, the series it belongs to, and the value. */
export type ChartPoint = { x: string; series: string; value: number | null };

/**
 * Points (one per x and series) as chart rows (one per x, a key per series, empty where a series has no value), and
 * the series in the given order. Charts are black and white, so every series after the first is dashed.
 */
export function toChartRows(seriesLabels: string[], points: ChartPoint[]): { rows: ChartRow[]; series: ChartSeries[] } {
  const series = seriesLabels.map((label, index) => ({ key: `s${index}`, label, dashed: index > 0 }));
  const keyOf = new Map(series.map(({ key, label }) => [label, key]));
  const empty = Object.fromEntries(series.map(({ key }) => [key, null]));
  const byX = new Map<string, ChartRow>();
  for (const point of points) {
    const key = keyOf.get(point.series);
    if (!key) continue;
    const row = byX.get(point.x) ?? { x: point.x, ...empty };
    row[key] = point.value;
    byX.set(point.x, row);
  }
  return { rows: [...byX.values()], series };
}

/** A line chart and what goes with it, shared by dashboards and Ask answers. */
export type TrendFigure = {
  rows: ChartRow[];
  xKey: string;
  series: ChartSeries[];
  /** A boolean field that draws a point filled, e.g. "into_fall". */
  filledKey?: string;
  /** Under the chart, e.g. "Filled points: continuing into fall." */
  caption?: string;
  /** A target value, drawn as a labelled line. */
  target?: number;
};

export function formatPercent(value: unknown): string {
  return typeof value === "number" ? `${value}%` : "—";
}

export type BarListItem = {
  label: string;
  value: number | null;
  /** The value as shown next to the bar, e.g. "78%" or "5.1 terms". */
  display: string;
  /** A short caution beside the value, e.g. "few students". */
  note?: string;
};

/** A bar's width as a percent of the track, capped at 100. */
export function barWidthPercent(value: number | null, max: number): number {
  if (value === null) return 0;
  return Math.min((value / max) * 100, 100);
}

/**
 * Whether a line chart point is drawn filled. By default the first series has hollow points and a
 * dashed series filled ones; `isFilled` overrides that per row (e.g. to mark fall terms).
 */
export function isPointFilled<Row>(
  series: ChartSeries,
  row: Row | undefined,
  isFilled?: (row: Row) => boolean,
): boolean {
  if (isFilled && row) return isFilled(row);
  return Boolean(series.dashed);
}

export type PieSlice = {
  label: string;
  value: number;
  display: string;
  /** Picks the color, so a group keeps it when filters drop others. */
  slot: number;
  /** A short caution beside the value, e.g. "few students". */
  note?: string;
};

const PIE_SLOT_COUNT = 6;

/** The validated categorical palette in globals.css. Pies stop at six parts, so slots never run out. */
export function getPieSliceColor(slot: number): string {
  return `var(--series-${(slot % PIE_SLOT_COUNT) + 1})`;
}

/** Chart config for a pie: one entry per slice, named by its label. */
export function buildPieChartConfig(slices: PieSlice[]): ChartConfig {
  return Object.fromEntries(slices.map((slice) => [slice.label, { label: slice.label }]));
}

/** Black and the chart accent, then grey for a third series. */
const COLUMN_COLORS = ["var(--foreground)", "var(--chart-accent)", "var(--muted-foreground)"];

export function getColumnColor(seriesIndex: number): string {
  return COLUMN_COLORS[seriesIndex % COLUMN_COLORS.length];
}

/** Chart config for columns: each series named, in its own color. */
export function buildColumnsChartConfig(series: ChartSeries[]): ChartConfig {
  return Object.fromEntries(series.map(({ key, label }, index) => [key, { label, color: getColumnColor(index) }]));
}

/** Which points a trend draws filled: rows whose `filledKey` field is true. None given, the default. */
export function buildIsPointFilled(filledKey: string | undefined): ((row: ChartRow) => boolean) | undefined {
  return filledKey ? (row) => Boolean(row[filledKey]) : undefined;
}

/**
 * Fills for the parts of a whole, in order. Charts are black and white, so parts step from solid to light, and the
 * fourth is striped. From the fifth part on, the fills repeat.
 */
/** Stands in for the striped pattern until a chart points it at its own pattern id (see stripesFor). */
const STRIPES_FILL = "url(#part-stripes)";

const PART_FILLS = [
  "var(--foreground)",
  "color-mix(in oklab, var(--foreground) 62%, var(--background))",
  "color-mix(in oklab, var(--foreground) 30%, var(--background))",
  STRIPES_FILL,
];

/** The fill for the part at `index`, and whether it's the striped one. */
export function partFill(index: number): { fill: string; isStriped: boolean } {
  const cycled = index % PART_FILLS.length;
  return { fill: PART_FILLS[cycled], isStriped: cycled === PART_FILLS.length - 1 };
}

/** Point a striped fill at one chart's own pattern, so two charts on a page don't share an SVG id. */
export function stripesFor(fill: string, patternId: string): string {
  return fill === STRIPES_FILL ? `url(#${patternId})` : fill;
}

/** The category axis every chart shares: bare ticks, one per category. Spread onto <XAxis>. */
export const categoryAxisProps = { tickLine: false, axisLine: false, tickMargin: 8, interval: 0 } as const;
