import { describe, expect, test } from "bun:test";

import { describeActivity, findReference } from "@/content/activity";

describe("describeActivity: Askme Analyst", () => {
  test("a question asked", () => {
    expect(describeActivity("askme_analyst.asked", { question: "Do older students come back?" })).toBe(
      "Asked Askme Analyst “Do older students come back?”",
    );
  });

  test("asked anyway, though it sounded like a Student Insight there is", () => {
    const details = {
      question: "Has our retention gone up?",
      similar_to: { id: "1", question: "What are our persistence and retention rates?", status: "published" },
    };
    expect(describeActivity("askme_analyst.asked", details)).toBe(
      "Asked Askme Analyst “Has our retention gone up?” anyway: it sounded like “What are our persistence and retention rates?”",
    );
  });

  test("AI failed, with the model and what kind of failure", () => {
    const details = {
      question: "Do older students come back?",
      model_label: "Claude Sonnet 5.5",
      error: "key_rejected",
    };
    expect(describeActivity("askme_analyst.ai_failed", details)).toBe(
      "Askme Analyst couldn't answer “Do older students come back?”: Claude Sonnet 5.5 failed (key rejected)",
    );
  });
});

describe("describeActivity: invite and reset links", () => {
  test("“an” invite link, “a” reset link", () => {
    expect(describeActivity("access_link.created", { name: "Kind Soul", kind: "invite" })).toBe(
      "Made Kind Soul an invite link",
    );
    expect(describeActivity("access_link.created", { name: "Kind Soul", kind: "reset" })).toBe(
      "Made Kind Soul a reset link",
    );
    expect(describeActivity("access_link.used", { kind: "reset" })).toBe("Set a password with a reset link");
  });
});

describe("findReference", () => {
  const reference = "019a8f3c-2b4d-7e10-9c3a-5d6e7f809a1b";

  test("from the whole error message, or the Reference alone", () => {
    const message = `The AI service rejected Braid's key. Tell an administrator. Reference: ${reference}`;
    expect(findReference(message)).toBe(reference);
    expect(findReference(` ${reference.toUpperCase()} `)).toBe(reference);
  });

  test("null when there isn't one", () => {
    expect(findReference("")).toBeNull();
    expect(findReference("019a8f3c-2b4d")).toBeNull();
  });
});
