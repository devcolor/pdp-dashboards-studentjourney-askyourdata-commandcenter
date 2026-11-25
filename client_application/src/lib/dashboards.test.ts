import { describe, expect, test } from "bun:test";

import { describeColumnDetail, describeTargetLine, type ProgressItem } from "@/lib/dashboards";

const withTarget: ProgressItem = {
  label: "Fall-to-fall retention",
  value: 48,
  display: "48%",
  target: 60,
  target_display: "60%",
  benchmark: 52,
  benchmark_display: "52%",
};

const withoutTarget: ProgressItem = {
  ...withTarget,
  target: null,
  target_display: null,
  benchmark: null,
  benchmark_display: null,
};

const texts = (item: ProgressItem, showTargetLine?: boolean) =>
  describeTargetLine(item, showTargetLine).map((part) => part.text);

describe("the line under a gauge", () => {
  test("names the target, the benchmark and the gap by default", () => {
    expect(texts(withTarget)).toEqual(["Target 60%", "All organizations 52%", "12 points to target"]);
  });

  test("says there's no target yet by default when there's neither target nor benchmark", () => {
    expect(texts(withoutTarget)).toEqual(["No target set yet"]);
  });

  test("is left out when the panel turns it off", () => {
    expect(texts(withTarget, false)).toEqual([]);
    expect(texts(withoutTarget, false)).toEqual([]);
  });
});

describe("a column's tooltip", () => {
  const row = { group: "Below 50%", pass_rate: 25, detail: "3 classes, 1 student" };

  test("adds the words its panel points to, such as how many the column counts", () => {
    expect(describeColumnDetail(row, "detail")).toBe("3 classes, 1 student");
  });

  test("adds nothing when the panel points to none, or the row has no words there", () => {
    expect(describeColumnDetail(row, null)).toBeNull();
    expect(describeColumnDetail(row, "pass_rate")).toBeNull();
    expect(describeColumnDetail(undefined, "detail")).toBeNull();
  });
});
