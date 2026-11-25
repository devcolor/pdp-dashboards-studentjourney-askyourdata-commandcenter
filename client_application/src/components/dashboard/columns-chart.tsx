"use client";

import { Bar, BarChart, CartesianGrid, LabelList, XAxis, YAxis } from "recharts";

import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { buildColumnsChartConfig, type ChartRow, type ChartSeries, formatPercent, getColumnColor } from "@/lib/charts";
import { describeColumnDetail } from "@/lib/dashboards";

type ColumnsChartProps = {
  rows: ChartRow[];
  xKey: string;
  series: ChartSeries[];
  /** A key in each row whose words the tooltip adds under the category, such as how many it counts. */
  detailKey?: string | null;
};

/** Columns side by side per category, all on one percent scale, as in the Student Journey brief. */
export function ColumnsChart({ rows, xKey, series, detailKey }: ColumnsChartProps) {
  // Every column is labeled with its value and its group, so a tooltip only helps with several series or a detail line;
  // otherwise it just covers the neighbouring column.
  const showsTooltip = series.length > 1 || Boolean(detailKey);
  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {series.map((part, index) => (
          <li key={part.key} className="flex items-center gap-1.5">
            <span aria-hidden className="size-2.5 rounded-sm" style={{ backgroundColor: getColumnColor(index) }} />
            {part.label}
          </li>
        ))}
      </ul>
      <ChartContainer config={buildColumnsChartConfig(series)} className="aspect-auto h-64 w-full">
        <BarChart data={rows} margin={{ top: 22, right: 0, bottom: 0, left: 0 }} barGap={2}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey={xKey} tickLine={false} axisLine={false} tickMargin={8} interval={0} fontSize={12} />
          <YAxis hide domain={[0, 100]} />
          {showsTooltip && (
            <ChartTooltip
              cursor={false}
              content={
                <ChartTooltipContent
                  indicator="dot"
                  formatter={(value, name, item) => (
                    <span className="flex w-full items-center justify-between gap-4">
                      <span className="flex items-center gap-1.5 text-muted-foreground">
                        <span
                          aria-hidden
                          className="size-2.5 shrink-0 rounded-[2px]"
                          style={{ backgroundColor: item.color }}
                        />
                        {series.find((part) => part.key === name)?.label ?? name}
                      </span>
                      <span className="font-mono font-medium text-foreground tabular-nums">{formatPercent(value)}</span>
                    </span>
                  )}
                  labelFormatter={
                    detailKey
                      ? (label, payload) => {
                          const detail = describeColumnDetail(payload?.[0]?.payload as ChartRow | undefined, detailKey);
                          return (
                            <>
                              {label}
                              {detail && <span className="block font-normal text-muted-foreground">{detail}</span>}
                            </>
                          );
                        }
                      : undefined
                  }
                />
              }
            />
          )}
          {series.map((part, index) => (
            <Bar
              key={part.key}
              dataKey={part.key}
              fill={getColumnColor(index)}
              radius={[4, 4, 0, 0]}
              maxBarSize={44}
              isAnimationActive={false}
            >
              <LabelList
                dataKey={part.key}
                position="top"
                className="fill-foreground text-[11px] font-semibold"
                formatter={formatPercent}
              />
            </Bar>
          ))}
        </BarChart>
      </ChartContainer>
    </div>
  );
}
