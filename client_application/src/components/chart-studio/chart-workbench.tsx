"use client";

import { ChartBuilder } from "@/components/chart-studio/chart-builder";
import { ChartKindPicker } from "@/components/chart-studio/chart-kind-picker";
import { ChartView } from "@/components/chart-studio/chart-preview";
import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { LoadError } from "@/components/load-error";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { starterCharts } from "@/content/chart-studio";
import { getCollege } from "@/content/colleges";
import { useChartResult } from "@/hooks/use-chart-result";
import type { ChartStudioState } from "@/hooks/use-chart-studio";
import { pickKind, toRequestSpec } from "@/lib/chart-studio";
import type { ChartRequestSpec } from "@/services/charts";

/**
 * Building a chart and seeing it: the fields and three boxes, the college it's for, then the chart the server builds from them
 * (or starting points before there is one). Chart Studio and the Student Insight Builder share it; `actions` are the buttons
 * beside the chart's title, which is shown once there's a chart.
 */
export function ChartWorkbench({ studio, actions }: { studio: ChartStudioState; actions?: React.ReactNode }) {
  const request = toRequestSpec(studio.spec);

  return (
    <ChartBuilder studio={studio}>
      <ChosenCollegeNote lead="Charting for" collegeName={getCollege(studio.spec.college).name} />
      <section aria-labelledby="chart-title" className="flex flex-col gap-5 rounded-2xl border p-5 @xl:p-6">
        {request ? (
          <BuiltChartCard studio={studio} request={request} actions={actions} />
        ) : (
          <StartHere studio={studio} />
        )}
      </section>
    </ChartBuilder>
  );
}

/** The chart the server builds from the boxes: its title, the kinds that fit, and the chart. */
function BuiltChartCard({
  studio,
  request,
  actions,
}: {
  studio: ChartStudioState;
  request: ChartRequestSpec;
  actions?: React.ReactNode;
}) {
  const { spec } = studio;
  const { resource, retry } = useChartResult(request, spec.college);

  if (resource.status === "loading")
    return <Skeleton className="h-72 w-full rounded-xl" aria-busy="true" aria-label="Loading chart" />;
  if (resource.status === "error")
    return (
      <LoadError title="This chart couldn't load." message={resource.message} onRetry={retry} className="min-h-72" />
    );

  const result = resource.data;
  const kind = pickKind(spec.kind, result.available_kinds);
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id="chart-title" className="min-w-0 text-lg font-semibold tracking-tight">
          {result.title}
        </h2>
        {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
      </div>
      <ChartKindPicker available={result.available_kinds} value={kind} onChange={studio.setKind} />
      <ChartView result={result} kind={kind} />
    </>
  );
}

function StartHere({ studio }: { studio: ChartStudioState }) {
  return (
    <div className="flex min-h-48 flex-col items-center justify-center gap-3 text-center">
      <h2 id="chart-title" className="sr-only">
        Build a chart
      </h2>
      <p className="max-w-md text-sm text-balance text-muted-foreground">
        Drag or click a measure into box 1 and a group into box 2. Or start from one of these:
      </p>
      <ul className="flex flex-wrap justify-center gap-2">
        {starterCharts.map((starter) => (
          <li key={starter.label}>
            <Button type="button" variant="outline" size="sm" onClick={() => studio.load(starter.spec)}>
              {starter.label}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
