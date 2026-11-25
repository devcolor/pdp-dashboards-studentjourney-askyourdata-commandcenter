"use client";

import { Check, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { AnswerBlock } from "@/components/ask/answer-block";
import { ChartKindPicker } from "@/components/chart-studio/chart-kind-picker";
import { InsightDraftCard } from "@/components/insight-builder/insight-draft-card";
import { Notice } from "@/components/notice";
import { buttonVariants } from "@/components/ui/button";
import { useSaveDraft } from "@/hooks/use-save-draft";
import { withKind } from "@/lib/askme-analyst";
import { formatElapsed } from "@/lib/timing";
import { whatIfHref } from "@/lib/what-if";
import type { AskmeAnalystResult } from "@/services/askme-analyst";
import type { ChartKind } from "@/services/charts";

/** The answer, drawn as the chart type picked, beside the insight it saves as (with that chart type). */
export function Answered({ result, took }: { result: AskmeAnalystResult; took: number }) {
  const { answer, draft, notAnInsight, sameQueryAs, whatIf, modelLabel } = result;
  const chart = answer?.chart ?? null;
  const [kind, setKind] = useState<ChartKind | null>(chart?.kind ?? null);
  const { saving, save } = useSaveDraft();
  const drawn = answer && chart && kind ? { ...answer, chart: { ...chart, kind } } : answer;
  const definition = draft && (kind ? withKind(draft.definition, kind) : draft.definition);

  return (
    <div className="grid items-start gap-6 @4xl:grid-cols-[3fr_2fr]">
      <div className="flex flex-col gap-3">
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Check aria-hidden className="size-3.5" />
          Done in {formatElapsed(took)} · {draft ? "Drafted" : "Read"} by {modelLabel}
        </p>
        {notAnInsight && <Notice>{notAnInsight}</Notice>}
        {whatIf && (
          <Link href={whatIfHref(whatIf)} className={buttonVariants({ size: "sm", className: "self-start" })}>
            <SlidersHorizontal aria-hidden />
            Open it in Askme What-If
          </Link>
        )}
        {/* Once saved, the chart stays as it was saved. */}
        {chart && kind && saving.status !== "saved" && (
          <ChartKindPicker available={chart.available_kinds} value={kind} onChange={setKind} />
        )}
        {drawn && <AnswerBlock answer={drawn} />}
      </div>
      {draft && definition && (
        <InsightDraftCard
          draft={draft}
          definition={definition}
          sameQueryAs={sameQueryAs}
          saving={saving}
          onSave={() => void save(draft, definition)}
        />
      )}
    </div>
  );
}
