import assert from "node:assert/strict";
import test from "node:test";

import { buildMatchMessage, buildReplyMessage, getAnswerHref } from "@/lib/ask";
import { askQuestion, SavedInsightMatchNotice } from "@/services/ask";

const asked = { id: "asked-1", question: "Do learners return next fall?", college: "MOCK", askedAt: 1 };
const candidates = [
  { id: "saved-1", question: "How is retention changing?", title: "Retention", category: "Retention" },
  { id: "saved-2", question: "What about persistence?", title: "Persistence", category: "Retention" },
];

test("AI-matched answers stay saved insights and link to the saved canvas", async () => {
  const original = globalThis.fetch;
  const match = { status: "matched", method: "ai", message: "I found a saved insight.", candidates: [candidates[0]] };
  globalThis.fetch = async (url, init) => {
    assert.equal(new URL(url, "http://localhost").pathname, "/api/v1/askme/ask");
    assert.deepEqual(JSON.parse(init.body), { question: asked.question, college: "MOCK" });
    return Response.json({
      answer: {
        source: "insight",
        chart: null,
        bullets: ["Saved evidence."],
        needs_attention: null,
        data_updated_at: null,
        computed_at: null,
      },
      match,
    });
  };
  try {
    const answer = await askQuestion(asked);
    assert.equal(answer.source, "insight");
    assert.deepEqual(answer.match, match);
    const reply = buildReplyMessage(answer);
    assert.equal(reply.answerHref, getAnswerHref(asked.id));
    assert.equal(reply.text, "I found a saved insight. Saved evidence.");
  } finally {
    globalThis.fetch = original;
  }
});

test("ambiguity is a clarification notice with selectable published questions", async () => {
  const original = globalThis.fetch;
  const match = { status: "ambiguous", method: "ai", message: "Which question do you mean?", candidates };
  globalThis.fetch = async () => Response.json({ answer: null, match });
  try {
    await assert.rejects(askQuestion(asked), (error) => {
      assert.ok(error instanceof SavedInsightMatchNotice);
      const reply = buildMatchMessage(error.match);
      assert.equal(reply.text, "Which question do you mean?");
      assert.deepEqual(
        reply.suggestions,
        candidates.map(({ id, question }) => ({ id, question })),
      );
      assert.equal(reply.answerHref, undefined);
      return true;
    });
  } finally {
    globalThis.fetch = original;
  }
});

for (const status of ["unmatched", "disabled", "unavailable"]) {
  test(`${status} is conveyed without inventing a saved answer or falling back to AI analysis`, async () => {
    const original = globalThis.fetch;
    let calls = 0;
    globalThis.fetch = async (url) => {
      calls++;
      assert.equal(new URL(url, "http://localhost").pathname, "/api/v1/askme/ask");
      return Response.json({
        answer: null,
        match: { status, method: status === "disabled" ? "none" : "ai", message: status, candidates: [] },
      });
    };
    try {
      await assert.rejects(askQuestion(asked), (error) => {
        assert.ok(error instanceof SavedInsightMatchNotice);
        assert.equal(error.message, status);
        assert.equal(buildMatchMessage(error.match).suggestions, undefined);
        return true;
      });
      assert.equal(calls, 1);
    } finally {
      globalThis.fetch = original;
    }
  });
}

test("old response envelopes still return null rather than fabricating matching information", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ answer: null });
  try {
    assert.equal(await askQuestion(asked), null);
  } finally {
    globalThis.fetch = original;
  }
});
