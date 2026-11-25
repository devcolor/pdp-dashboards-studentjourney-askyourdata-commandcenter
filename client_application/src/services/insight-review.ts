import { apiRequest } from "@/lib/api-client";
import type { InsightDefinition } from "@/services/insight-library";

export type ReviewStatus = {
  available: boolean;
  publication_review_required: boolean;
  reason: string | null;
  model: string;
};
export type InsightReview = {
  items: { id: string; question: string; category: string; status: string }[];
  pairs: {
    first_id: string;
    second_id: string;
    classification: "duplicate" | "related";
    reason: string;
    confidence: "high" | "medium" | "low";
  }[];
  reviewed_count: number;
  model: string;
  review_token: string | null;
  notice: string;
};

export function fetchInsightReviewStatus(): Promise<ReviewStatus> {
  return apiRequest("/insights/review-status", { cache: "no-store" });
}

export function reviewInsights(definition?: InsightDefinition, insightId?: string): Promise<InsightReview> {
  return apiRequest("/insights/review", {
    method: "POST",
    json: { definition: definition ?? null, insight_id: insightId ?? null },
    cache: "no-store",
    timeoutMs: 185_000,
  });
}
