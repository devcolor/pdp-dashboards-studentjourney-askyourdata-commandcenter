import { ArrowUpRight, Lightbulb } from "lucide-react";
import Link from "next/link";

import { Panel } from "@/components/panel";
import { Button, buttonVariants } from "@/components/ui/button";
import { studentInsightsHref } from "@/lib/ask";
import type { AiUnavailable } from "@/lib/ai-unavailable";
import { needsAiNote } from "@/lib/askme-analyst";
import type { InsightRef } from "@/lib/insight-builder";

/**
 * The published Student Insight a question sounds like: open it to read in Askme › Top Student Insights, as everyone sees
 * it, or Askme with AI anyway (noted in Usage & Activity). While AI can't be used (`unavailable`), "Askme with AI
 * anyway" stays in view, greyed out, and says why.
 */
export function SoundsLike({
  similar,
  unavailable,
  onAskAnyway,
}: {
  similar: InsightRef;
  unavailable?: AiUnavailable;
  onAskAnyway: () => void;
}) {
  const canAsk = !unavailable;
  return (
    <Panel aria-labelledby="sounds-like-heading">
      <div className="flex flex-col gap-1.5">
        <h2 id="sounds-like-heading" className="flex items-center gap-2 font-semibold tracking-tight">
          <Lightbulb aria-hidden className="size-4 shrink-0 text-muted-foreground" />
          This sounds like a Student Insight we already have
        </h2>
        <p className="text-sm font-medium">&ldquo;{similar.question}&rdquo;</p>
        <p className="text-xs text-muted-foreground">Open it to view the latest answer.</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Link href={studentInsightsHref(similar.question)} className={buttonVariants({ size: "sm" })}>
          <ArrowUpRight aria-hidden />
          Open it
        </Link>
        {/* aria-disabled, not disabled: it stays reachable by keyboard, with its reason beside it. */}
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={canAsk ? onAskAnyway : undefined}
          aria-disabled={!canAsk}
          aria-describedby={canAsk ? undefined : "ask-anyway-needs-ai"}
          className={canAsk ? undefined : "cursor-not-allowed opacity-50"}
        >
          Askme with AI anyway
        </Button>
        {unavailable && (
          <span id="ask-anyway-needs-ai" className="text-xs text-muted-foreground">
            {needsAiNote(unavailable)}
          </span>
        )}
      </div>
    </Panel>
  );
}
