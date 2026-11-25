import { describe, expect, test } from "bun:test";

import { collegeName } from "@/lib/shared-pages";

describe("the college a shared page names", () => {
  test("a share made at Example College B names Example College B", () => {
    expect(collegeName("EXAMPLE_B")).toBe("Example College B");
  });

  test("MockCollege, which isn't a partner college, by its name in the college list", () => {
    expect(collegeName("MOCK")).toBe("MockCollege");
  });

  test("no college, or one that isn't known, names none", () => {
    expect(collegeName(undefined)).toBeNull();
    expect(collegeName("XYZ")).toBeNull();
  });
});
