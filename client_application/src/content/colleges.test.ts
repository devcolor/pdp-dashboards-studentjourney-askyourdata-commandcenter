import { describe, expect, test } from "bun:test";

import { toUploadCode } from "@/content/colleges";

describe("the upload and SQL college codes", () => {
  test("each college maps to its lower-case code", () => {
    expect(toUploadCode("EXAMPLE_A")).toBe("example_a");
    expect(toUploadCode("EXAMPLE_B")).toBe("example_b");
    expect(toUploadCode("MOCK")).toBe("mock");
  });
});
