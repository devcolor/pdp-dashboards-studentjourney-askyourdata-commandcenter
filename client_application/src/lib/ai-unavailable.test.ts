import { describe, expect, test } from "bun:test";

import { describeUnavailable, unavailableReason } from "@/lib/ai-unavailable";
import { ApiError } from "@/lib/api-client";

const ANALYST = {
  feature: "Askme Analyst",
  stillWorks: "You can still type a question to find Student Insights that already answer it.",
};

describe("describeUnavailable", () => {
  test("AI off reads as the college's choice, and says what still works", () => {
    const words = describeUnavailable("ai_off", "AI is turned off for your college.", ANALYST);
    expect(words.title).toBe("AI answers are turned off for your college");
    expect(words.body).toContain("chosen to keep AI off");
    expect(words.body).toContain("find Student Insights");
  });

  test("the server's switch off is not blamed on the college, and passes on what to change", () => {
    const message = "AI is turned off on Braid's server. Whoever runs the server can turn it on (ASK_AI_ENABLED).";
    const words = describeUnavailable("server_off", message, ANALYST);
    expect(words.title).toBe("AI is turned off on Braid's server");
    expect(words.title).not.toContain("college");
    expect(words.fix).toBe(message);
  });

  test("models not allowed names the feature, and what to change, from the server", () => {
    const message = "Askme Analyst needs Claude Opus 5.5 or Claude Sonnet 5.5, and AI Settings doesn't allow it.";
    const words = describeUnavailable("models_not_allowed", message, ANALYST);
    expect(words.title).toBe("AI is on, but not for Askme Analyst");
    expect(words.fix).toBe(message);
  });
});

describe("unavailableReason", () => {
  const refused = (status: number, code: string) => new ApiError("refused", status, { error: { code } });

  test("reads why from a 503's code", () => {
    expect(unavailableReason(refused(503, "server_off"))).toBe("server_off");
    expect(unavailableReason(refused(503, "ai_off"))).toBe("ai_off");
    expect(unavailableReason(refused(503, "models_not_allowed"))).toBe("models_not_allowed");
  });

  test("any other error is a real failure", () => {
    expect(unavailableReason(refused(502, "ai_failed"))).toBeNull();
    expect(unavailableReason(refused(503, "service_unavailable"))).toBeNull();
    expect(unavailableReason(new Error("network"))).toBeNull();
  });
});
