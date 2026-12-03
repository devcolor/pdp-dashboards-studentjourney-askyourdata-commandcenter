"use client";

import { CartesianGrid, Line, LineChart, ReferenceLine, XAxis, YAxis } from "recharts";

import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { type ChartSeries, categoryAxisProps, isPointFilled, monochromeChartConfig } from "@/lib/charts";

type ChartRow = Record<string, string | number | boolean | null>;

type TrendChartProps<Row extends ChartRow> = {
  rows: Row[];
  xKey: string;
  series: ChartSeries[];
  unit?: string;
  /** Per-row override: true draws that point filled, false hollow (used for "into fall"). */
  isFilled?: (row: Row) => boolean;
  /** A target, drawn as a faint labelled line; the chart's range stretches to include it. */
  target?: number;
};

type DotProps<Row> = { cx?: number; cy?: number; index?: number; payload?: Row };

/** The chart's margin and the x-axis padding on each side: the first and last points sit this far in. */
const PLOT_MARGIN = 8;
const AXIS_PADDING = 12;
const POINT_INSET = PLOT_MARGIN + AXIS_PADDING;
/** Room each point needs for its value; with more points than fit, the chart and its values scroll sideways together. */
const MIN_POINT_WIDTH = 44;

/** Where the point at `index` of `count` sits across the plot, as CSS: evenly spaced, inset on both sides. */
function pointLeft(index: number, count: number): string {
  if (count < 2) return "50%";
  return `calc(${POINT_INSET}px + (100% - ${2 * POINT_INSET}px) * ${index / (count - 1)})`;
}

/** Black-and-white line chart with each line's values underneath, every value under its own point. */
export function TrendChart<Row extends ChartRow>({
  rows,
  xKey,
  series,
  unit = "%",
  isFilled,
  target,
}: TrendChartProps<Row>) {
  return (
    <div className="overflow-x-auto">
      <div className="flex flex-col gap-4" style={{ minWidth: rows.length * MIN_POINT_WIDTH }}>
        <ChartContainer config={monochromeChartConfig(series)} className="aspect-auto h-44 w-full">
          <LineChart data={rows} margin={{ top: 12, right: PLOT_MARGIN, bottom: 0, left: PLOT_MARGIN }}>
            <CartesianGrid vertical={false} strokeDasharray="2 4" />
            <XAxis dataKey={xKey} {...categoryAxisProps} padding={{ left: AXIS_PADDING, right: AXIS_PADDING }} />
            <YAxis hide domain={["dataMin - 8", "dataMax + 4"]} />
            <ChartTooltip cursor={false} content={<ChartTooltipContent indicator="line" />} />
            {target !== undefined && (
              <ReferenceLine
                y={target}
                ifOverflow="extendDomain"
                stroke="var(--muted-foreground)"
                strokeDasharray="2 3"
                label={{
                  value: `Target ${target}${unit}`,
                  position: "insideTopRight",
                  fontSize: 11,
                  fill: "var(--muted-foreground)",
                }}
              />
            )}
            {series.map((line) => (
              <Line
                key={line.key}
                dataKey={line.key}
                type="linear"
                stroke="var(--foreground)"
                strokeWidth={1.75}
                strokeDasharray={line.dashed ? "5 4" : undefined}
                isAnimationActive={false}
                dot={(dot: DotProps<Row>) => (
                  <circle
                    key={`${line.key}-${dot.index}`}
                    cx={dot.cx}
                    cy={dot.cy}
                    r={4.5}
                    stroke="var(--foreground)"
                    strokeWidth={1.75}
                    fill={isPointFilled(line, dot.payload, isFilled) ? "var(--chart-accent)" : "var(--background)"}
                  />
                )}
              />
            ))}
          </LineChart>
        </ChartContainer>

        <div className="flex flex-col text-[11px] tabular-nums @xl:text-xs">
          {series.map((line) => (
            <div
              key={line.key}
              role="group"
              aria-label={line.label}
              className="flex flex-col gap-1 border-t py-1.5 first:border-t-0"
            >
              <span className="text-muted-foreground">
                <span
                  aria-hidden
                  className="mr-1.5 inline-block w-4 border-t-2 border-foreground align-middle"
                  style={line.dashed ? { borderTopStyle: "dashed" } : undefined}
                />
                {line.label}
              </span>
              <ul className="relative h-4">
                {rows.map((row, index) => (
                  <li
                    key={String(row[xKey])}
                    className="absolute -translate-x-1/2 font-semibold whitespace-nowrap"
                    style={{ left: pointLeft(index, rows.length) }}
                  >
                    <span className="sr-only">{String(row[xKey])}: </span>
                    {row[line.key] === null ? "—" : `${row[line.key]}${unit}`}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
