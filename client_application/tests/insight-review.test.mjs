import assert from "node:assert/strict";
import test from "node:test";

import { fetchInsightReviewStatus, reviewInsights } from "@/services/insight-review";
import { updateInsight } from "@/services/insight-library";

test("review status is a no-store request with no credential in the browser", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    assert.equal(new URL(url, "http://localhost").pathname, "/api/v1/insights/review-status");
    assert.equal(init.cache, "no-store");
    assert.equal(init.headers.Authorization, undefined);
    return Response.json({ available: false, reason: "Configure key on server", model: "claude-opus-4-7" });
  };
  try {
    assert.equal((await fetchInsightReviewStatus()).available, false);
  } finally {
    globalThis.fetch = original;
  }
});

test("Top Insights requests a library review, not a new Ask Data analysis", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    assert.equal(new URL(url, "http://localhost").pathname, "/api/v1/insights/review");
    assert.equal(init.method, "POST");
    assert.deepEqual(JSON.parse(init.body), { definition: null, insight_id: null });
    assert.equal(init.cache, "no-store");
    return Response.json({ pairs: [], items: [], review_token: null });
  };
  try {
    assert.deepEqual((await reviewInsights()).pairs, []);
  } finally {
    globalThis.fetch = original;
  }
});

test("candidate reviews pass the definition and own id for contextual matching and self-exclusion", async () => {
  const original = globalThis.fetch;
  const definition = { question: "Do students return?", chart: { measures: ["retention"], across: "cohort_year" } };
  globalThis.fetch = async (_url, init) => {
    assert.deepEqual(JSON.parse(init.body), { definition, insight_id: "own-id" });
    return Response.json({ review_token: "signed-review" });
  };
  try {
    assert.equal((await reviewInsights(definition, "own-id")).review_token, "signed-review");
  } finally {
    globalThis.fetch = original;
  }
});

test("publication sends review acknowledgement and preserves server rejection of stale reviews", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    assert.equal(new URL(url, "http://localhost").pathname, "/api/v1/insights/own-id");
    assert.equal(init.method, "PATCH");
    assert.deepEqual(JSON.parse(init.body), {
      status: "published",
      review_token: "signed-review",
      acknowledge_duplicates: true,
    });
    return Response.json({ error: { message: "Review expired" } }, { status: 409 });
  };
  try {
    await assert.rejects(
      updateInsight("own-id", {
        status: "published",
        review_token: "signed-review",
        acknowledge_duplicates: true,
      }),
      /Review expired/,
    );
  } finally {
    globalThis.fetch = original;
  }
});
