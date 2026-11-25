import { describe, expect, test } from "bun:test";

import { askmeAnalystHref, buildMatchMessage, searchFromLink, studentInsightsHref } from "@/lib/ask";
import type { SavedInsightMatch } from "@/services/ask";

describe("studentInsightsHref", () => {
  test("opens Student Insights with the question searched, and reads back as it was", () => {
    const href = studentInsightsHref("What are our persistence & retention rates?");
    expect(href.startsWith("/askme/top-insights?search=")).toBe(true);
    expect(searchFromLink(new URL(href, "http://localhost").searchParams)).toBe(
      "What are our persistence & retention rates?",
    );
  });

  test("a link without a search asks for nothing", () => {
    expect(searchFromLink(new URLSearchParams())).toBe("");
  });
});

describe("Askme hands a question to Askme Analyst", () => {
  const unmatched: SavedInsightMatch = {
    status: "unmatched",
    method: "ai",
    message: "No saved answer yet.",
    candidates: [],
  };

  test("the link carries the question, typed in", () => {
    const href = askmeAnalystHref("Do older students come back & stay?");
    expect(href.startsWith("/askme-with-ai?question=")).toBe(true);
    expect(new URL(href, "http://localhost").searchParams.get("question")).toBe("Do older students come back & stay?");
  });

  test("only a question no Student Insight answers is handed over", () => {
    expect(buildMatchMessage(unmatched, "Do older students come back?")).toMatchObject({
      unanswered: "Do older students come back?",
    });
    const ambiguous: SavedInsightMatch = { ...unmatched, status: "ambiguous" };
    expect(buildMatchMessage(ambiguous, "retention?")).toMatchObject({ unanswered: undefined });
  });
});
