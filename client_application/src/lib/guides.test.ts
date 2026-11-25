import { describe, expect, test } from "bun:test";

import { headingId, parseGuide } from "@/lib/guides";

describe("parseGuide", () => {
  test("reads the title, headings, paragraphs, lists, tables and quotes", () => {
    const { title, blocks } = parseGuide(
      [
        "# How to use it",
        "",
        "**For:** staff.",
        "",
        "Wraps",
        "onto two lines.",
        "",
        "> **Note.** A quote",
        "> on two lines.",
        "",
        "## 1. Choose",
        "",
        "- one",
        "  continued",
        "- two",
        "",
        "| Choice | Means |",
        "| --- | --- |",
        "| **Outcome** | What you want. |",
        "",
        "### Or ask",
      ].join("\n"),
    );
    expect(title).toBe("How to use it");
    expect(blocks).toEqual([
      { type: "text", text: "**For:** staff." },
      { type: "text", text: "Wraps onto two lines." },
      { type: "quote", text: "**Note.** A quote on two lines." },
      { type: "heading", level: 2, text: "1. Choose", id: "choose" },
      { type: "list", ordered: false, items: ["one continued", "two"] },
      { type: "table", header: ["Choice", "Means"], rows: [["**Outcome**", "What you want."]] },
      { type: "heading", level: 3, text: "Or ask", id: "or-ask" },
    ]);
  });

  test("a blank line between items keeps one list; a paragraph between them makes two", () => {
    expect(parseGuide("- a\n\n- b").blocks).toEqual([{ type: "list", ordered: false, items: ["a", "b"] }]);
    expect(parseGuide("- a\n\nbetween\n\n- b").blocks).toEqual([
      { type: "list", ordered: false, items: ["a"] },
      { type: "text", text: "between" },
      { type: "list", ordered: false, items: ["b"] },
    ]);
  });

  test("numbered items make a numbered list, apart from a bulleted one", () => {
    expect(parseGuide("1. **The gap.** Wraps\n   on.\n2. Two\n- bullet").blocks).toEqual([
      { type: "list", ordered: true, items: ["**The gap.** Wraps on.", "Two"] },
      { type: "list", ordered: false, items: ["bullet"] },
    ]);
  });
});

describe("headingId", () => {
  test("drops a step number and punctuation", () => {
    expect(headingId("2. Read the answer")).toBe("read-the-answer");
    expect(headingId('"This gap could go either way"')).toBe("this-gap-could-go-either-way");
    expect(headingId("Why: the gap in your data")).toBe("why-the-gap-in-your-data");
  });
});
