"use client";

import { SegmentedControl } from "@/components/segmented-control";
import { useChartOptions } from "@/hooks/use-chart-options";
import type { ChartKind } from "@/services/charts";

/** The chart types that fit a chart, recommended first, and why the first is recommended. Nothing when none fit. */
export function ChartKindPicker({
  available,
  value,
  onChange,
}: {
  available: ChartKind[];
  value: ChartKind;
  onChange: (kind: ChartKind) => void;
}) {
  const options = useChartOptions();
  const kinds = available.flatMap((id) => options.chart_kinds.filter((option) => option.id === id));
  const [recommended] = kinds;
  if (!recommended) return null;
  return (
    <div className="flex flex-col gap-1">
      <SegmentedControl label="Chart type" options={kinds} value={value} onChange={onChange} />
      <p className="text-xs text-muted-foreground">
        Recommended: {recommended.label}, for {recommended.good_for}.
      </p>
    </div>
  );
}
