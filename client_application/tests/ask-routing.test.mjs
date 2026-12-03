import assert from "node:assert/strict";
import test from "node:test";

import { buildReplyMessage, getAnswerHref } from "@/lib/ask";
import { askQuestion, toAnswer } from "@/services/ask";

const question = { id: "question-1", question: "How is retention?", college: "EXAMPLE_B", askedAt: 1 };
const serverAnswer = (source) => ({
  source,
  chart: null,
  bullets: ["A result"],
  needs_attention: null,
  data_updated_at: null,
  computed_at: null,
});

test("answers open on Askme, and the chat reply links there", () => {
  assert.equal(getAnswerHref("id"), "/askme?answer=id");
  const reply = buildReplyMessage(toAnswer(question, serverAnswer("insight")));
  assert.equal(reply.answerHref, getAnswerHref(question.id));
  assert.equal(reply.text, "A result");
});

test("Askme sends only the question and the college", async () => {
  const original = globalThis.fetch;
  const requests = [];
  globalThis.fetch = async (url, init) => {
    requests.push({ path: new URL(url, "http://localhost").pathname, body: JSON.parse(init.body) });
    return Response.json({ answer: serverAnswer("insight") });
  };
  try {
    const answer = await askQuestion(question);
    assert.deepEqual(requests, [
      { path: "/api/v1/askme/ask", body: { question: question.question, college: "EXAMPLE_B" } },
    ]);
    assert.equal(answer.source, "insight");
  } finally {
    globalThis.fetch = original;
  }
});

test("Askme refuses an answer that isn't from a published insight", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ answer: serverAnswer("ai") });
  try {
    await assert.rejects(askQuestion(question), /non-insight answer/);
  } finally {
    globalThis.fetch = original;
  }
});
