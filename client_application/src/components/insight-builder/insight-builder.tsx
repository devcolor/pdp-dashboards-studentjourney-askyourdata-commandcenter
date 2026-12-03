"use client";

import { Plus } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { StudentInsightsReview } from "@/components/ask/insight-review";
import { ChartOptionsProvider } from "@/components/chart-options-provider";
import { InsightEditor } from "@/components/insight-builder/insight-editor";
import { LibraryList } from "@/components/insight-builder/library-list";
import { LoadError } from "@/components/load-error";
import { Notice } from "@/components/notice";
import { SegmentedControl } from "@/components/segmented-control";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { useChartOptions } from "@/hooks/use-chart-options";
import { useScopeCollege } from "@/hooks/use-college";
import { useOnChange } from "@/hooks/use-on-change";
import { describeError } from "@/lib/errors";
import {
  blankDraft,
  draftFrom,
  draftFromLink,
  insightIdFromLink,
  type InsightDraft,
  type LibraryFilter,
  libraryFilters,
  matchesFilter,
  stepPosition,
} from "@/lib/insight-builder";
import type { CollegeId } from "@/services/charts";
import {
  deleteInsightCategory,
  fetchInsightCategories,
  fetchInsightLibrary,
  type InsightCategory,
  type InsightRecord,
  updateInsight,
  updateInsightCategory,
} from "@/services/insight-library";

const loadLibrary = () =>
  Promise.all([fetchInsightLibrary(), fetchInsightCategories()]).then(([records, categories]) => ({
    records,
    categories,
  }));

/**
 * Analyst Workspace › Student Insight Builder: every insight Askme answers from, and the editor to write a new one or change
 * one.
 */
export function InsightBuilder() {
  return (
    <ChartOptionsProvider name="Student Insight Builder">
      <Library />
    </ChartOptionsProvider>
  );
}

/** What the editor has open, and a key that starts the editor afresh for each insight opened. */
type Editing = { draft: InsightDraft; attention: string | null; key: string };

function editingRecord(record: InsightRecord, college: CollegeId): Editing {
  return { draft: draftFrom(record, college), attention: record.needs_attention, key: record.id };
}

function Library() {
  const { resource, retry, refresh } = useApiResource(loadLibrary);
  const options = useChartOptions();
  const college = useScopeCollege();
  const searchParams = useSearchParams();
  const [editing, setEditing] = useState<Editing | null>(null);
  // A link opens an insight: Chart Studio's "Save as insight" with its chart in the boxes, Askme Analyst's draft, a
  // question people asked (Command Center › Usage & Activity) with its wording filled in, or one there is by its id.
  // An insight a link names by its id: the library loads again (it may be one saved since), then it opens.
  const [linkedId, setLinkedId] = useState<string | null>(null);
  const linkArrived = useOnChange(
    searchParams.toString(),
    (link) => {
      if (!link) return;
      const draft = draftFromLink(searchParams, options, college);
      const id = insightIdFromLink(searchParams);
      setEditing(draft && { draft, attention: null, key: link });
      setLinkedId(id);
      if (id) retry();
    },
    "",
  );
  if (!linkArrived && linkedId && resource.status === "success") {
    const record = resource.data.records.find((candidate) => candidate.id === linkedId);
    setLinkedId(null);
    if (record) setEditing(editingRecord(record, college));
  }
  const router = useRouter();
  const pathname = usePathname();
  const hasLink = searchParams.size > 0;
  // Once opened, the link leaves the address, so going back to the list doesn't open it again.
  useEffect(() => {
    if (hasLink) router.replace(pathname, { scroll: false });
  }, [hasLink, pathname, router]);
  const [filter, setFilter] = useState<LibraryFilter>("all");
  const [notice, setNotice] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (resource.status === "loading")
    return <Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label="Loading the insights" />;
  if (resource.status === "error")
    return (
      <LoadError title="The insights couldn't load." message={resource.message} onRetry={retry} className="min-h-96" />
    );

  const { records, categories } = resource.data;

  /** One change to the list: then it's loaded again to show the new order, or the server's reason is shown. */
  async function change(action: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await action();
      refresh();
      return true;
    } catch (refusal) {
      setProblem(describeError(refusal));
      return false;
    } finally {
      setBusy(false);
    }
  }

  const insightsIn = (categoryId: string) => records.filter((record) => record.category_id === categoryId);

  function moveInsight(record: InsightRecord, step: -1 | 1) {
    const siblings = insightsIn(record.category_id);
    const position = stepPosition(siblings.indexOf(record), siblings.length, step);
    if (position !== null) void change(() => updateInsight(record.id, { position }));
  }

  function moveCategory(category: InsightCategory, step: -1 | 1) {
    const position = stepPosition(categories.indexOf(category), categories.length, step);
    if (position !== null) void change(() => updateInsightCategory(category.id, { position }));
  }

  if (editing)
    return (
      <InsightEditor
        key={editing.key}
        initial={editing.draft}
        attention={editing.attention}
        categories={categories}
        onDone={(message) => {
          setEditing(null);
          setNotice(message);
          if (message) retry();
        }}
      />
    );

  const hasMatches =
    categories.length > 0 && (filter === "all" || records.some((record) => matchesFilter(record, filter)));
  return (
    <section aria-labelledby="insights-heading" className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="insights-heading" className="text-xl font-semibold tracking-tight">
          Insights
        </h2>
        <div className="flex flex-wrap items-center gap-3">
          <SegmentedControl label="Show" options={libraryFilters(records)} value={filter} onChange={setFilter} />
          <Button
            type="button"
            onClick={() => setEditing({ draft: blankDraft(college), attention: null, key: `new-${Date.now()}` })}
          >
            <Plus aria-hidden />
            New Student Insight
          </Button>
        </div>
      </div>
      {notice && <Notice>{notice}</Notice>}
      {problem && (
        <p role="alert" className="rounded-xl border border-dashed px-4 py-3 text-sm">
          <span className="font-medium">Not changed:</span> {problem}
        </p>
      )}
      <StudentInsightsReview />
      {filter === "all" && (
        <p className="text-xs text-muted-foreground">
          This is the order Askme › Top Student Insights lists them in. Use the arrows to move an insight or a category.
        </p>
      )}
      {hasMatches ? (
        <LibraryList
          categories={categories}
          records={records}
          filter={filter}
          busy={busy}
          actions={{
            onEdit: (record) => setEditing(editingRecord(record, college)),
            onMoveInsight: moveInsight,
            onMoveInsightTo: (record, categoryId) =>
              void change(() => updateInsight(record.id, { category_id: categoryId })),
            onRenameCategory: (category, name) => change(() => updateInsightCategory(category.id, { name })),
            onMoveCategory: moveCategory,
            onDeleteCategory: (category) => void change(() => deleteInsightCategory(category.id)),
          }}
        />
      ) : (
        <p className="rounded-2xl border border-dashed p-8 text-center text-sm text-muted-foreground">
          No insights here.
        </p>
      )}
    </section>
  );
}
