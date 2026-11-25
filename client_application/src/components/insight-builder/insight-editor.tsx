"use client";

import { ArrowLeft, X } from "lucide-react";
import { useState } from "react";

import { ChartWorkbench } from "@/components/chart-studio/chart-workbench";
import { InsightReviewResults } from "@/components/ask/insight-review";
import { BulletsEditor } from "@/components/insight-builder/bullets-editor";
import { DuplicateNotice } from "@/components/insight-builder/duplicate-notice";
import { TopInsightCard } from "@/components/insight-builder/insight-preview";
import { SqlEditor } from "@/components/insight-builder/sql-editor";
import { LabeledSelect } from "@/components/labeled-select";
import { Notice } from "@/components/notice";
import { Pill } from "@/components/pill";
import { SegmentedControl } from "@/components/segmented-control";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useChartStudio } from "@/hooks/use-chart-studio";
import { useInsightPreview } from "@/hooks/use-insight-preview";
import { useApiResource } from "@/hooks/use-api-resource";
import { pickKind, toRequestSpec } from "@/lib/chart-studio";
import { describeError } from "@/lib/errors";
import {
  answersAskedQuestion,
  duplicateOf,
  type InsightDraft,
  type InsightRef,
  sqlFromChart,
  statusLabels,
  toDefinition,
} from "@/lib/insight-builder";
import {
  createInsight,
  createInsightCategory,
  type InsightCategory,
  type InsightRecord,
  type InsightStatus,
  updateInsight,
} from "@/services/insight-library";
import { runChart } from "@/services/charts";
import { fetchInsightReviewStatus, reviewInsights, type InsightReview } from "@/services/insight-review";

/** What the list says once an insight is saved, by where it now stands. */
const savedMessages: Record<InsightStatus, (question: string) => string> = {
  draft: (question) => `Saved “${question}” as a draft. Only the Student Insight Builder shows it.`,
  published: (question) => `Published “${question}”. Askme answers it now, for every college.`,
  retired: (question) => `Retired “${question}”. Askme no longer answers it; it stays here.`,
};

type Builder = "boxes" | "sql";

const builders: { id: Builder; label: string }[] = [
  { id: "boxes", label: "Chart boxes" },
  { id: "sql", label: "SQL" },
];

/**
 * One insight being written or changed, in four steps, data first: (1) its chart, from the boxes or its own SQL, drawn
 * under them; (2) its question and the chart's title; (3) the answer's points, beside the full Student Insight they make, as
 * Askme will show it; (4) how people find it. Publishing runs it for every college first, and the server says which one
 * can't answer it, if any.
 */
export function InsightEditor({
  initial,
  attention,
  categories: loadedCategories,
  onDone,
}: {
  initial: InsightDraft;
  /** Why the saved insight can't be published as it is, if it can't. */
  attention: string | null;
  categories: InsightCategory[];
  /** Back to the list, saying what was saved (nothing when it's left unsaved). */
  onDone: (message: string | null) => void;
}) {
  const studio = useChartStudio(initial.chart);
  const [draft, setDraft] = useState(initial);
  const [categories, setCategories] = useState(loadedCategories);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // A save refused because another insight in use runs the same query: a link to that one.
  const [duplicate, setDuplicate] = useState<InsightRef | null>(null);
  const reviewAvailability = useApiResource(fetchInsightReviewStatus);
  const [checked, setChecked] = useState<{ definition: string; result: InsightReview } | null>(null);
  const [reviewing, setReviewing] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [acknowledged, setAcknowledged] = useState(false);
  // A keyword typed but not yet added counts, so nobody has to press Add before saving.
  const [typedKeyword, setTypedKeyword] = useState("");
  // The SQL the boxes' chart started this query from, so going back to the boxes only asks when it was changed.
  const [prefilled, setPrefilled] = useState<string | null>(null);
  const [confirmingBoxes, setConfirmingBoxes] = useState(false);
  const [switchNotice, setSwitchNotice] = useState<string | null>(null);
  const set = (patch: Partial<InsightDraft>) => setDraft((current) => ({ ...current, ...patch }));

  const keywords = withKeyword(draft.keywords, typedKeyword);
  const { previewDefinition, definition, missingToPreview, missingToSave } = toDefinition({
    ...draft,
    keywords,
    chart: studio.spec,
  });
  const preview = useInsightPreview(previewDefinition, studio.spec.college);
  const previewed = preview.resource.status === "success" ? preview.resource.data : null;
  const hasChart = Boolean(previewed?.answer.chart);
  const blocker = missingToSave ?? (draft.categoryId ? null : "Still needed: a category.");
  const currentDefinition = JSON.stringify(definition);
  const currentReview = checked?.definition === currentDefinition ? checked.result : null;
  const hasDuplicates = currentReview?.pairs.some((pair) => pair.classification === "duplicate") ?? false;
  const reviewNeeded = reviewAvailability.resource.status === "success" && reviewAvailability.resource.data.available;
  const reviewRequired =
    reviewAvailability.resource.status === "success" && reviewAvailability.resource.data.publication_review_required;
  const reviewBlocker = reviewRequired && (!currentReview || (hasDuplicates && !acknowledged));
  const reviewFields = {
    review_token: currentReview?.review_token ?? undefined,
    acknowledge_duplicates: !!currentReview && acknowledged,
  };

  async function checkDuplicates() {
    if (!definition) return;
    setReviewing(true);
    setReviewError(null);
    setChecked(null);
    setAcknowledged(false);
    const snapshot = JSON.stringify(definition);
    try {
      setChecked({ definition: snapshot, result: await reviewInsights(definition, draft.id ?? undefined) });
    } catch (failure) {
      setReviewError(describeError(failure));
    } finally {
      setReviewing(false);
    }
  }
  const hasPoint = draft.bullets.some((bullet) => bullet.trim());
  const builder: Builder = draft.sql ? "sql" : "boxes";
  // What the server said about the query: a refused request, or an answer it couldn't give.
  const sqlProblem = !draft.sql
    ? null
    : preview.resource.status === "error"
      ? preview.resource.message
      : (previewed?.answer.needsAttention ?? null);

  /** The boxes' chart as SQL to edit: the query the server writes for them, asked for now so it matches the boxes. */
  async function switchToSql() {
    const request = toRequestSpec(studio.spec);
    if (!request) {
      setSwitchNotice("Pick a measure and a group first: the SQL starts from the chart they build.");
      return;
    }
    setSwitchNotice(null);
    try {
      const chart = await runChart(request, studio.spec.college);
      const sql = sqlFromChart(chart, studio.spec.college, pickKind(studio.spec.kind, chart.available_kinds));
      setPrefilled(sql.sql_query);
      set({ sql });
    } catch (refusal) {
      setSwitchNotice(`This chart couldn't be built: ${describeError(refusal)}`);
    }
  }

  function switchToBoxes() {
    setConfirmingBoxes(false);
    setSwitchNotice(null);
    set({ sql: null });
  }

  function chooseBuilder(next: Builder) {
    if (next === builder) return;
    if (next === "sql") void switchToSql();
    // A query that's still the boxes' own is safe to drop; one that was written or changed is asked about first.
    else if (draft.sql?.sql_query === prefilled) switchToBoxes();
    else setConfirmingBoxes(true);
  }
  // A point naming what the chart doesn't have: Askme couldn't answer it, so it can be saved but not published.
  const brokenPoint = hasChart ? (previewed?.writtenBullets.findIndex((bullet) => bullet.problem) ?? -1) : -1;
  const publishBlocker =
    blocker ??
    (brokenPoint >= 0 ? `Point ${brokenPoint + 1} can't be filled in yet: step 3 says why. Fix it to publish.` : null);

  /** Run one change to the server, then go back to the list; or stay, saying why it was refused. */
  async function run(change: () => Promise<InsightRecord>) {
    setBusy(true);
    setError(null);
    setDuplicate(null);
    try {
      const record = await change();
      onDone(savedMessages[record.status](record.definition.question));
    } catch (refusal) {
      const same = duplicateOf(refusal);
      if (same) setDuplicate(same);
      else setError(describeError(refusal));
    } finally {
      setBusy(false);
    }
  }

  /** Save the recipe, then move it to `status` if asked. A draft that saves but can't be published stays a draft. */
  const save = (status?: InsightStatus) =>
    run(async () => {
      if (!definition || !draft.categoryId) throw new Error(blocker ?? "It can't be saved yet.");
      const saved = draft.id
        ? await updateInsight(draft.id, { definition, category_id: draft.categoryId, ...reviewFields })
        : await createInsight(draft.categoryId, definition);
      set({ id: saved.id, status: saved.status });
      return status && status !== saved.status ? updateInsight(saved.id, { status, ...reviewFields }) : saved;
    });

  /** Retire it, or bring it back as a draft, without saving other changes. */
  const moveTo = (status: InsightStatus) => draft.id && run(() => updateInsight(draft.id as string, { status }));

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button type="button" variant="ghost" size="sm" onClick={() => onDone(null)}>
          <ArrowLeft aria-hidden />
          All insights
        </Button>
        <Pill variant={draft.status === "published" ? "solid" : "outline"}>
          {draft.status ? statusLabels[draft.status] : "New"}
        </Pill>
      </div>
      {attention && (
        <p role="status" className="rounded-xl border border-dashed p-4 text-sm">
          <span className="font-medium">Needs attention:</span> {attention}
        </p>
      )}

      {answersAskedQuestion(initial) && (
        <Notice>
          <span className="font-medium">Answering a question people asked:</span> &ldquo;{initial.question}&rdquo;.
          Build the chart that answers it; its wording is already in step 2.
        </Notice>
      )}

      <Step
        number={1}
        title="The chart"
        hint={
          draft.sql
            ? "This insight answers with its own SQL. Change it and the Student Insight in step 3 follows."
            : "Start from the data: pick what to measure and how to group it, and the chart draws right away. Small groups are left out."
        }
      >
        <div className="flex flex-col gap-2">
          <SegmentedControl label="Build the chart with" options={builders} value={builder} onChange={chooseBuilder} />
          {switchNotice && (
            <p role="status" className="text-xs text-muted-foreground">
              {switchNotice}
            </p>
          )}
          {confirmingBoxes && (
            <div
              role="alertdialog"
              aria-label="Replace your SQL"
              className="flex flex-col gap-2 rounded-xl border border-dashed p-4 text-sm"
            >
              <p>
                Go back to the chart boxes? The SQL you wrote or changed here is dropped, and the boxes build the chart
                again.
              </p>
              <div className="flex gap-2">
                <Button type="button" size="sm" onClick={switchToBoxes}>
                  Replace my SQL
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => setConfirmingBoxes(false)}>
                  Keep my SQL
                </Button>
              </div>
            </div>
          )}
        </div>
        {draft.sql ? (
          <SqlEditor sql={draft.sql} onChange={(sql) => set({ sql })} problem={sqlProblem} />
        ) : (
          <ChartWorkbench studio={studio} />
        )}
      </Step>

      <Step
        number={2}
        title="The question"
        hint="What people ask, as Student Insights lists it, and the chart's title."
      >
        <div className="grid gap-4 @xl:grid-cols-2">
          <TextField
            label="As people will see it in Student Insights"
            value={draft.question}
            onChange={(question) => set({ question })}
            placeholder="Do part-time students come back the next fall?"
          />
          <TextField
            label="The chart's title, without the college (it's added for each one)"
            value={draft.title}
            onChange={(title) => set({ title })}
            placeholder="Retention, by cohort"
          />
        </div>
      </Step>

      {/* The points sit beside the whole Student Insight they make; on a narrow screen it comes first, above them. */}
      <div className="grid gap-8 @2xl:grid-cols-2 @2xl:items-start">
        <div className="@2xl:sticky @2xl:top-4 @2xl:order-last @2xl:max-h-[calc(100vh-2rem)] @2xl:overflow-y-auto">
          <TopInsightCard
            studio={studio}
            resource={preview.resource}
            retry={preview.retry}
            isSettling={preview.isSettling}
            showsCollege={builder === "sql"}
            waitingFor={missingToPreview}
            unwritten={{
              question: draft.question.trim() ? undefined : "Your question goes here. Write it in step 2.",
              title: draft.title.trim() ? undefined : "The chart keeps its own title until you write one in step 2.",
              bullets: hasPoint
                ? "None of your points can be filled in at this college yet: step 3 says why."
                : "Your answer goes here. Write a point about the chart in step 3.",
            }}
          />
        </div>

        <Step
          number={3}
          title="The answer"
          hint="Say what the chart shows, in up to three short points. Click a number to add it: it updates on its own when the data does."
        >
          <BulletsEditor
            bullets={draft.bullets}
            onChange={(bullets) => set({ bullets })}
            numbers={hasChart && previewed ? previewed.numbers : null}
            written={hasChart && previewed ? previewed.writtenBullets : null}
          />
        </Step>
      </div>

      <Step
        number={4}
        title="How people find it"
        hint="The topic Top Student Insights lists it under, and the words that pick it when someone asks."
      >
        <div className="grid gap-6 @xl:grid-cols-2">
          <CategoryField
            categories={categories}
            value={draft.categoryId}
            onChange={(categoryId) => set({ categoryId })}
            onAdded={(category) => {
              setCategories((current) => [...current, category]);
              set({ categoryId: category.id });
            }}
          />
          <KeywordsField
            keywords={draft.keywords}
            onChange={(keywords) => set({ keywords })}
            typed={typedKeyword}
            onTyped={setTypedKeyword}
          />
        </div>
      </Step>

      <div className="flex flex-col gap-3 border-t pt-6">
        <div className="flex flex-col gap-3 rounded-xl border p-4">
          <h3 className="text-sm font-semibold">Context and duplicate review</h3>
          <p className="text-xs text-muted-foreground">
            Compare this question against published insights and active drafts before publishing. Saving drafts never
            requires AI.
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={busy || reviewing || !!blocker || !reviewNeeded}
            onClick={() => void checkDuplicates()}
          >
            {reviewing ? "Checking context…" : "Check duplicates"}
          </Button>
          {reviewAvailability.resource.status === "success" && !reviewAvailability.resource.data.available && (
            <p className="text-xs text-muted-foreground">
              {reviewAvailability.resource.data.reason}{" "}
              {reviewRequired
                ? "Enable the configured review model in AI Settings before publishing."
                : "The non-AI publishing workflow remains available."}
            </p>
          )}
          {reviewAvailability.resource.status === "error" && (
            <p role="alert" className="text-sm">
              Review availability could not load.{" "}
              <button type="button" className="underline" onClick={reviewAvailability.retry}>
                Retry
              </button>
            </p>
          )}
          {reviewError && (
            <p role="alert" className="text-sm">
              {reviewError}
            </p>
          )}
          {checked && !currentReview && (
            <p role="status" className="text-sm">
              The definition changed. Check duplicates again before publishing.
            </p>
          )}
          {currentReview && <InsightReviewResults review={currentReview} />}
          {hasDuplicates && (
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={acknowledged}
                onChange={(event) => setAcknowledged(event.target.checked)}
              />
              I reviewed these possible duplicates and want to publish this distinct insight anyway.
            </label>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {draft.status === "published" ? (
            <>
              <Button
                type="button"
                disabled={busy || reviewing || !!publishBlocker || reviewBlocker}
                onClick={() => save()}
              >
                Save changes
              </Button>
              <Button type="button" variant="ghost" disabled={busy} onClick={() => moveTo("retired")}>
                Retire
              </Button>
            </>
          ) : draft.status === "retired" ? (
            <>
              <Button type="button" variant="outline" disabled={busy || !!blocker} onClick={() => save()}>
                Save
              </Button>
              <Button type="button" variant="ghost" disabled={busy} onClick={() => moveTo("draft")}>
                Back to drafts
              </Button>
            </>
          ) : (
            <>
              <Button
                type="button"
                disabled={busy || reviewing || !!publishBlocker || reviewBlocker}
                onClick={() => save("published")}
              >
                Publish
              </Button>
              <Button type="button" variant="outline" disabled={busy || !!blocker} onClick={() => save()}>
                Save draft
              </Button>
              {draft.status === "draft" && (
                <Button type="button" variant="ghost" disabled={busy} onClick={() => moveTo("retired")}>
                  Retire
                </Button>
              )}
            </>
          )}
          {busy && (
            <span role="status" className="text-xs text-muted-foreground">
              Saving… publishing runs it for every college first.
            </span>
          )}
        </div>
        {duplicate ? (
          <DuplicateNotice of={duplicate} />
        ) : error ? (
          <p role="alert" className="text-sm">
            <span className="font-medium">Not saved as asked:</span> {error}
          </p>
        ) : (
          <p className="text-xs text-muted-foreground">
            {publishBlocker ??
              "Publishing shares it in Askme › Top Student Insights for every college. Retiring keeps it here but stops Askme answering from it."}
          </p>
        )}
      </div>
    </div>
  );
}

function Step({
  number,
  title,
  hint,
  children,
}: {
  number: number;
  title: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-labelledby={`step-${number}`} className="flex flex-col gap-4 rounded-2xl border p-5 @xl:p-6">
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className="flex size-7 shrink-0 items-center justify-center rounded-full bg-foreground text-sm font-semibold text-background"
        >
          {number}
        </span>
        <div>
          <h2 id={`step-${number}`} className="text-lg font-semibold tracking-tight">
            {title}
          </h2>
          {hint && <p className="text-sm text-muted-foreground">{hint}</p>}
        </div>
      </div>
      {children}
    </section>
  );
}

function TextField({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm font-medium">
      {label}
      <Input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        className="h-10 font-normal"
      />
    </label>
  );
}

/** The keywords with the one being typed, unless it's empty or already there. */
function withKeyword(keywords: string[], typed: string): string[] {
  const keyword = typed.trim();
  return keyword && !keywords.some((other) => other.toLowerCase() === keyword.toLowerCase())
    ? [...keywords, keyword]
    : keywords;
}

/** Words that pick this insight when someone's question contains them. What's typed counts before it's added. */
function KeywordsField({
  keywords,
  onChange,
  typed,
  onTyped,
}: {
  keywords: string[];
  onChange: (keywords: string[]) => void;
  typed: string;
  onTyped: (typed: string) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm font-medium">Keywords</span>
      <p className="text-xs text-muted-foreground">
        Askme picks this insight when a question contains them: the most matches wins. Add starts another one.
      </p>
      <ul className="flex flex-wrap gap-1.5">
        {keywords.map((keyword) => (
          <li key={keyword}>
            <span className="inline-flex items-center gap-1 rounded-full bg-muted py-0.5 pr-1 pl-2.5 text-xs">
              {keyword}
              <button
                type="button"
                aria-label={`Remove ${keyword}`}
                onClick={() => onChange(keywords.filter((other) => other !== keyword))}
                className="rounded-full p-0.5 hover:bg-foreground/10"
              >
                <X aria-hidden className="size-3" />
              </button>
            </span>
          </li>
        ))}
      </ul>
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          onChange(withKeyword(keywords, typed));
          onTyped("");
        }}
      >
        <Input
          value={typed}
          onChange={(event) => onTyped(event.target.value)}
          placeholder="part-time retention"
          aria-label="Add a keyword"
          className="h-9"
        />
        <Button type="submit" variant="outline" size="sm">
          Add
        </Button>
      </form>
    </div>
  );
}

function CategoryField({
  categories,
  value,
  onChange,
  onAdded,
}: {
  categories: InsightCategory[];
  value: string | null;
  onChange: (categoryId: string) => void;
  onAdded: (category: InsightCategory) => void;
}) {
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-1.5">
      <LabeledSelect
        label="Category"
        items={categories.map((category) => ({ value: category.id, label: category.name }))}
        value={value}
        onValueChange={onChange}
      />
      <form
        className="flex gap-2"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!name.trim()) return;
          try {
            onAdded(await createInsightCategory(name.trim()));
            setName("");
            setError(null);
          } catch (refusal) {
            setError(describeError(refusal));
          }
        }}
      >
        <Input
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Or add a category"
          aria-label="New category"
          className="h-9"
        />
        <Button type="submit" variant="outline" size="sm">
          Add
        </Button>
      </form>
      {error && (
        <p role="alert" className="text-xs">
          {error}
        </p>
      )}
    </div>
  );
}
