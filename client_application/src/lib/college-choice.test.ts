import { afterEach, describe, expect, test } from "bun:test";

import { COLLEGE_STORAGE_KEY, readCollege, resolveCollege, saveCollege } from "@/lib/college-choice";

/** A stand-in for the browser's localStorage, optionally one that refuses every call (a blocked or full store). */
function installStorage({ broken = false } = {}): Map<string, string> {
  const items = new Map<string, string>();
  const fail = () => {
    throw new Error("storage blocked");
  };
  const storage = {
    getItem: broken ? fail : (key: string) => items.get(key) ?? null,
    setItem: broken ? fail : (key: string, value: string) => void items.set(key, value),
  };
  Object.assign(globalThis, { window: { localStorage: storage, dispatchEvent: () => true } });
  return items;
}

afterEach(() => {
  delete (globalThis as { window?: unknown }).window;
});

describe("the remembered college", () => {
  test("starts on MockCollege when nothing is remembered", () => {
    installStorage();
    expect(readCollege()).toBe("MOCK");
  });

  test("comes back as it was chosen", () => {
    installStorage();
    saveCollege("EXAMPLE_B");
    expect(readCollege()).toBe("EXAMPLE_B");
  });

  test("falls back to MockCollege when what's stored isn't a college", () => {
    const items = installStorage();
    items.set(COLLEGE_STORAGE_KEY, JSON.stringify("example_a"));
    expect(readCollege()).toBe("MOCK");
    items.set(COLLEGE_STORAGE_KEY, "not json");
    expect(readCollege()).toBe("MOCK");
  });

  test("works without storage: MockCollege, and choosing doesn't throw", () => {
    installStorage({ broken: true });
    expect(() => saveCollege("EXAMPLE_A")).not.toThrow();
    expect(readCollege()).toBe("MOCK");
  });
});

describe("which college a page shows", () => {
  test("a college in the address beats the remembered one", () => {
    expect(resolveCollege("EXAMPLE_A", "EXAMPLE_B")).toBe("EXAMPLE_A");
  });

  test("an address value that isn't a college is ignored", () => {
    expect(resolveCollege("example_a", "EXAMPLE_B")).toBe("EXAMPLE_B");
    expect(resolveCollege("", "EXAMPLE_B")).toBe("EXAMPLE_B");
  });

  test("with neither, MockCollege", () => {
    expect(resolveCollege(null, null)).toBe("MOCK");
    expect(resolveCollege(undefined, "Somewhere")).toBe("MOCK");
  });
});
