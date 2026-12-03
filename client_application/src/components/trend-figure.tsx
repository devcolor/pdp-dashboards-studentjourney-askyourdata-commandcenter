"use client";

import { TrendChart } from "@/components/charts/trend-chart";
import { buildIsPointFilled, type TrendFigure as TrendFigureData } from "@/lib/charts";

/** A line chart with its values table and caption; points can be filled per row with `filledKey`. */
export function TrendFigure({ figure }: { figure: TrendFigureData }) {
  return (
    <figure className="flex min-w-0 flex-col gap-2">
      <TrendChart
        rows={figure.rows}
        xKey={figure.xKey}
        series={figure.series}
        isFilled={buildIsPointFilled(figure.filledKey)}
        target={figure.target}
      />
      {figure.caption && <figcaption className="text-xs text-muted-foreground">{figure.caption}</figcaption>}
    </figure>
  );
}
