import assert from "node:assert/strict";
import test from "node:test";

async function withEnvironment(values, run) {
  const keys = ["NEXT_PUBLIC_APP_ENV", "NEXT_PUBLIC_API_BASE_URL"];
  const original = Object.fromEntries(keys.map((key) => [key, process.env[key]]));
  try {
    for (const key of keys) {
      if (values[key] === undefined) delete process.env[key];
      else process.env[key] = values[key];
    }
    await run();
  } finally {
    for (const key of keys) {
      if (original[key] === undefined) delete process.env[key];
      else process.env[key] = original[key];
    }
  }
}

test("production defaults to the same-origin API, with docs hidden", async () => {
  await withEnvironment({ NEXT_PUBLIC_APP_ENV: "production" }, async () => {
    const { env } = await import("../src/lib/env.ts?hosted-production");
    assert.equal(env.apiBaseUrl, "/api/v1");
    assert.equal(env.apiDocsUrl, null);
    assert.equal(env.sandboxEnabled, false);
  });
});

test("staging supports a relative API without invalid URL construction", async () => {
  await withEnvironment(
    {
      NEXT_PUBLIC_APP_ENV: "staging",
      NEXT_PUBLIC_API_BASE_URL: "/api/v1",
    },
    async () => {
      const { env } = await import("../src/lib/env.ts?hosted-staging");
      assert.equal(env.apiBaseUrl, "/api/v1");
      assert.equal(env.apiDocsUrl, "/docs");
    },
  );
});

test("development uses the same-origin proxy and absolute overrides work", async () => {
  await withEnvironment({ NEXT_PUBLIC_APP_ENV: "development" }, async () => {
    const { env } = await import("../src/lib/env.ts?hosted-local");
    assert.equal(env.apiBaseUrl, "/api/v1");
  });
  await withEnvironment(
    {
      NEXT_PUBLIC_APP_ENV: "staging",
      NEXT_PUBLIC_API_BASE_URL: "https://backend.example/api/v1",
    },
    async () => {
      const { env } = await import("../src/lib/env.ts?hosted-override");
      assert.equal(env.apiBaseUrl, "https://backend.example/api/v1");
      assert.equal(env.apiDocsUrl, "https://backend.example/docs");
    },
  );
});
