"use client";

import { AnswerBlock, type Unwritten } from "@/components/ask/answer-block";
import { LoadError } from "@/components/load-error";
import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { Skeleton } from "@/components/ui/skeleton";
import type { Resource } from "@/hooks/use-api-resource";
import type { ChartStudioState } from "@/hooks/use-chart-studio";
import { getCollege } from "@/content/colleges";
import type { InsightPreview } from "@/services/insight-library";

type PreviewResource = Resource<InsightPreview | null>;

/**
 * The Student Insight being built, as Askme will show it, for the chosen college, from the latest data: it changes as the
 * steps are filled in, and what's still unwritten is marked where it goes. Its chart type is picked under the chart in
 * step 1, where the server says which fit.
 */
export function TopInsightCard({
  studio,
  resource,
  retry,
  isSettling,
  showsCollege,
  waitingFor,
  unwritten,
}: {
  /** The chart boxes, which hold the college chosen in the college selector. */
  studio: ChartStudioState;
  resource: PreviewResource;
  retry: () => void;
  isSettling: boolean;
  /** Whether to say which college it's for here: not when the chart boxes in step 1 already do. */
  showsCollege: boolean;
  /** What to add before there's anything to show. */
  waitingFor: string | null;
  unwritten: Unwritten;
}) {
  return (
    <section aria-labelledby="top-insight-heading" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="top-insight-heading" className="text-lg font-semibold tracking-tight">
          Your Student Insight
        </h2>
        <PreviewStatus resource={resource} isSettling={isSettling} />
      </div>
      {showsCollege && <ChosenCollegeNote lead="Previewing for" collegeName={getCollege(studio.spec.college).name} />}

      <PreviewAnswer resource={resource} retry={retry} waitingFor={waitingFor} unwritten={unwritten} />
    </section>
  );
}

/** Whether the preview is catching up with a change, or shows the latest answer. */
export function PreviewStatus({ resource, isSettling }: { resource: PreviewResource; isSettling: boolean }) {
  return (
    <p role="status" className="text-xs text-muted-foreground">
      {isSettling || resource.status === "loading" ? "Updating…" : "As Askme shows it, from the latest data"}
    </p>
  );
}

/** The previewed answer, laid out as Askme's are; or why there's none yet. */
export function PreviewAnswer({
  resource,
  retry,
  waitingFor,
  unwritten,
}: {
  resource: PreviewResource;
  retry: () => void;
  waitingFor: string | null;
  unwritten?: Unwritten;
}) {
  if (resource.status === "error")
    return (
      <LoadError title="The preview couldn't load." message={resource.message} onRetry={retry} className="min-h-48" />
    );
  if (resource.status === "success" && resource.data)
    return <AnswerBlock answer={resource.data.answer} unwritten={unwritten} />;
  if (resource.status === "loading")
    return <Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label="Loading the preview" />;
  return (
    <p className="rounded-2xl border border-dashed p-8 text-center text-sm text-muted-foreground">
      {waitingFor ?? "Nothing to preview yet."}
    </p>
  );
}
