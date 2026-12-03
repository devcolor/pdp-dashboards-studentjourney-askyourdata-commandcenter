"use client";

import { BookmarkPlus } from "lucide-react";
import { useState } from "react";

import { ChartOptionsProvider } from "@/components/chart-options-provider";
import { InsightDraftCard } from "@/components/insight-builder/insight-draft-card";
import { Panel } from "@/components/panel";
import { Button } from "@/components/ui/button";
import { useSaveDraft } from "@/hooks/use-save-draft";
import { describeError } from "@/lib/errors";
import { draftWhatIfInsight, type WhatIfAnswer, type WhatIfDraft } from "@/services/what-if";

type Drafting =
  { status: "idle" | "drafting" } | { status: "drafted"; draft: WhatIfDraft } | { status: "error"; message: string };

/**
 * Keep the gap behind a what-if as a Student Insight draft, which Askme answers from the latest data once published. Only
 * the measured gap is kept (the outcome across cohort years, split by the lever), never the estimate. Drafted on request,
 * then saved like Askme Analyst's drafts.
 */
export function KeepAsInsight({ answer }: { answer: WhatIfAnswer }) {
  const [drafting, setDrafting] = useState<Drafting>({ status: "idle" });
  const { saving, save } = useSaveDraft();

  async function draft() {
    setDrafting({ status: "drafting" });
    try {
      setDrafting({ status: "drafted", draft: await draftWhatIfInsight(answer.outcome.id, answer.lever.id) });
    } catch (error) {
      setDrafting({ status: "error", message: describeError(error) });
    }
  }

  if (drafting.status === "drafted") {
    const { insight_draft: insight, same_query_as: sameQueryAs } = drafting.draft;
    // The card names the chart in the catalog's words.
    return (
      <ChartOptionsProvider name="The Student Insight draft">
        <InsightDraftCard
          draft={insight}
          definition={insight.definition}
          sameQueryAs={sameQueryAs}
          saving={saving}
          onSave={() => void save(insight, insight.definition)}
        />
      </ChartOptionsProvider>
    );
  }
  return (
    <Panel aria-labelledby="what-if-keep-heading" className="gap-3">
      <header className="flex items-center gap-2">
        <BookmarkPlus aria-hidden className="size-4 text-muted-foreground" />
        <h2 id="what-if-keep-heading" className="font-semibold tracking-tight">
          Save as a Student Insight
        </h2>
      </header>
      <p className="text-sm text-balance text-muted-foreground">
        Save {answer.outcome.label.toLowerCase()} by {answer.lever.label.toLowerCase()} as a Student Insight draft.
      </p>
      <Button
        type="button"
        size="sm"
        variant="outline"
        className="self-start"
        onClick={() => void draft()}
        disabled={drafting.status === "drafting"}
      >
        {drafting.status === "drafting" ? "Drafting…" : "Draft a Student Insight"}
      </Button>
      {drafting.status === "error" && (
        <p role="alert" className="text-sm text-destructive">
          It couldn&apos;t be drafted: {drafting.message}
        </p>
      )}
    </Panel>
  );
}
