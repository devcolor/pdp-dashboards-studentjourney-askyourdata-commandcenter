import { describe, expect, test } from "bun:test";

import { formatElapsed } from "@/lib/timing";

describe("formatElapsed", () => {
  test.each([
    [0, "0:00"],
    [999, "0:00"],
    [42_000, "0:42"],
    [65_400, "1:05"],
  ])("%d ms reads as %s", (milliseconds, text) => {
    expect(formatElapsed(milliseconds)).toBe(text);
  });
});
