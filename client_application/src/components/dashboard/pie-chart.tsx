"use client";

import { Cell, Pie, PieChart as RechartsPieChart } from "recharts";

import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { buildPieChartConfig, getPieSliceColor, type PieSlice } from "@/lib/charts";

/** One whole split into a few parts, with every part named and valued beside it, so color is never the only key. */
export function PieChart({ slices }: { slices: PieSlice[] }) {
  return (
    <div className="flex flex-col items-center gap-5 @sm:flex-row @sm:gap-6 group-data-[sheet]/report:gap-4">
      <ChartContainer
        config={buildPieChartConfig(slices)}
        className="aspect-square size-40 shrink-0 group-data-[sheet]/report:size-24"
      >
        <RechartsPieChart>
          <ChartTooltip
            cursor={false}
            content={
              <ChartTooltipContent
                hideLabel
                nameKey="label"
                formatter={(_value, _name, item) => (
                  <span className="flex w-full justify-between gap-4">
                    {item.payload.label}
                    <span className="font-semibold tabular-nums">{item.payload.display}</span>
                  </span>
                )}
              />
            }
          />
          <Pie
            data={slices}
            dataKey="value"
            nameKey="label"
            outerRadius="100%"
            startAngle={90}
            endAngle={-270}
            stroke="var(--card)"
            strokeWidth={2}
            isAnimationActive={false}
          >
            {slices.map((slice) => (
              <Cell key={slice.label} fill={getPieSliceColor(slice.slot)} />
            ))}
          </Pie>
        </RechartsPieChart>
      </ChartContainer>

      <ul className="flex w-full min-w-0 flex-col gap-2 text-sm group-data-[sheet]/report:gap-1 group-data-[sheet]/report:text-xs">
        {slices.map((slice) => (
          <li key={slice.label} className="flex items-center gap-2.5">
            <span
              aria-hidden
              className="size-2.5 shrink-0 rounded-sm"
              style={{ backgroundColor: getPieSliceColor(slice.slot) }}
            />
            <span className="flex min-w-0 flex-1 flex-col leading-snug">
              {slice.label}
              {slice.note && <span className="text-xs text-muted-foreground">{slice.note}</span>}
            </span>
            <span className="font-semibold tabular-nums">{slice.display}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
