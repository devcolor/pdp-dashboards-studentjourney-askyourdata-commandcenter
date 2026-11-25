"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { useApiResource } from "@/hooks/use-api-resource";
import { describeError } from "@/lib/errors";
import { sanitizeProviderText } from "@/lib/provider-neutral";
import { fetchInsightReviewStatus, reviewInsights, type InsightReview } from "@/services/insight-review";

/**
 * Student Insight Builder: AI looks across the published Student Insights for questions that repeat each other, to
 * tidy up any published before the duplicate rule. For analysts only, so it lives in the Builder, not in Askme.
 */
export function StudentInsightsReview() {
  const { resource, retry } = useApiResource(fetchInsightReviewStatus);
  const [review, setReview] = useState<InsightReview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function assess() {
    setBusy(true);
    setError(null);
    setReview(null);
    try {
      setReview(await reviewInsights());
    } catch (failure) {
      setError(sanitizeProviderText(describeError(failure)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="AI insight review" className="flex flex-col gap-3 rounded-2xl border p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold">Keep Student Insight questions distinct</h3>
          <p className="text-xs text-muted-foreground">
            AI compares the published Student Insights for questions that repeat each other. Nothing is changed or
            removed.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          disabled={busy || resource.status !== "success" || !resource.data.available}
          onClick={() => void assess()}
        >
          {busy ? "Reviewing…" : "Review with AI"}
        </Button>
      </div>
      {resource.status === "success" && !resource.data.available && (
        <p className="text-xs text-muted-foreground">
          {sanitizeProviderText(resource.data.reason)} You can still browse all insights.
        </p>
      )}
      {resource.status === "error" && (
        <p role="alert" className="text-sm">
          Review availability could not load.{" "}
          <button type="button" className="underline" onClick={retry}>
            Retry
          </button>
        </p>
      )}
      {busy && (
        <p role="status" className="text-sm">
          Assessing the published insight library. This can take a couple of minutes.
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm">
          Review unavailable: {error}
        </p>
      )}
      {review && <InsightReviewResults review={review} />}
    </section>
  );
}

export function InsightReviewResults({ review }: { review: InsightReview }) {
  const items = new Map(review.items.map((item) => [item.id, item]));
  const duplicates = review.pairs.filter((pair) => pair.classification === "duplicate");
  return (
    <div className="flex flex-col gap-3 text-sm" aria-live="polite">
      <p>
        Reviewed {review.reviewed_count} insights with AI.{" "}
        {duplicates.length
          ? `${duplicates.length} possible duplicate pair(s).`
          : "No duplicate suggestions were returned."}
      </p>
      {review.pairs.length > 0 && (
        <ul className="flex flex-col gap-3">
          {review.pairs.map((pair) => (
            <li key={[pair.first_id, pair.second_id].sort().join(":")} className="rounded-xl bg-muted p-3">
              <p className="font-medium">
                {pair.classification === "duplicate" ? "Possible duplicate" : "Related, not a duplicate"} ·{" "}
                {pair.confidence} confidence
              </p>
              <p>“{items.get(pair.first_id)?.question}”</p>
              <p>“{items.get(pair.second_id)?.question}”</p>
              <p className="mt-1 text-muted-foreground">{sanitizeProviderText(pair.reason)}</p>
            </li>
          ))}
        </ul>
      )}
      <p className="text-xs text-muted-foreground">{sanitizeProviderText(review.notice)}</p>
      {duplicates.length > 0 && (
        <p className="text-xs text-muted-foreground">Revise or retire one of them in the list below.</p>
      )}
    </div>
  );
}
