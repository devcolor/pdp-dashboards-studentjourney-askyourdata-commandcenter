"use client";

import { DashboardCard } from "@/components/dashboard/dashboard-card";
import { ColumnsChart } from "@/components/dashboard/columns-chart";
import { GroupedBars } from "@/components/dashboard/grouped-bars";
import { PieChart } from "@/components/dashboard/pie-chart";
import { ProgressGauges } from "@/components/dashboard/progress-gauges";
import { BarList } from "@/components/charts/bar-list";
import { TrendFigure } from "@/components/trend-figure";
import { type DashboardPanel, isPanelEmpty, toBarListItems, toPieSlices, toTrendFigure } from "@/lib/dashboards";

/**
 * Draws any panel the API sends, by its kind: a trend, bars, columns, a pie or progress to target. With nothing to
 * draw, it says so, in the panel's own words when it has them (such as which upload fills it).
 */
export function DashboardPanelView({ panel, className }: { panel: DashboardPanel; className?: string }) {
  return (
    <DashboardCard title={panel.title} className={className}>
      {isPanelEmpty(panel) ? (
        <p className="text-sm text-muted-foreground">{panel.empty_message ?? "No students match these filters."}</p>
      ) : (
        <>
          {panel.kind === "trend" && <TrendFigure figure={toTrendFigure(panel)} />}
          {panel.kind === "bars" && <BarList items={toBarListItems(panel.items)} max={panel.max_value} />}
          {panel.kind === "grouped_bars" && <GroupedBars panel={panel} />}
          {panel.kind === "columns" && (
            <ColumnsChart rows={panel.rows} xKey={panel.x_key} series={panel.series} detailKey={panel.detail_key} />
          )}
          {panel.kind === "pie" && <PieChart slices={toPieSlices(panel.items)} />}
          {panel.kind === "progress" && <ProgressGauges items={panel.items} showTargetLine={panel.show_target_line} />}
          {panel.kind !== "trend" && panel.caption && <p className="text-xs text-muted-foreground">{panel.caption}</p>}
        </>
      )}
    </DashboardCard>
  );
}
