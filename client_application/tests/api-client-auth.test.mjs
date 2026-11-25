import assert from "node:assert/strict";
import test from "node:test";

import { ApiError, apiNdjsonStream, apiRequest } from "@/lib/api-client";

test("JSON and streaming writes retain the request-forgery header and caller cancellation", async () => {
  const original = globalThis.fetch;
  const controller = new AbortController();
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    return url.endsWith("/stream") ? new Response('{"type":"complete","answer":null}\n') : Response.json({ ok: true });
  };
  try {
    await apiRequest("/ask", { method: "POST", json: {}, signal: controller.signal });
    await apiNdjsonStream("/askme-with-ai/analyst/stream", {
      method: "POST",
      json: {},
      signal: controller.signal,
      onRecord: () => {},
    });
    for (const { init } of calls) {
      assert.equal(init.headers["X-Requested-By"], "pdp-kit");
      assert.equal(init.headers["Content-Type"], "application/json");
      assert.equal(init.signal.aborted, false);
    }
    assert.match(calls[1].init.headers.Accept, /application\/x-ndjson/);
    controller.abort();
    assert.ok(calls.every(({ init }) => init.signal.aborted));
  } finally {
    globalThis.fetch = original;
  }
});

test("reads do not acquire a write header", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async (_url, init) => {
    assert.equal(init.headers["X-Requested-By"], undefined);
    return Response.json({});
  };
  try {
    await apiRequest("/insights");
  } finally {
    globalThis.fetch = original;
  }
});

for (const streaming of [false, true]) {
  test(`${streaming ? "streaming" : "JSON"} 401 returns to sign-in, unless explicitly disabled`, async () => {
    const originalFetch = globalThis.fetch;
    const originalWindow = globalThis.window;
    const redirects = [];
    globalThis.window = {
      location: {
        pathname: "/askme-with-ai/analyst",
        search: "?question=q1",
        assign: (url) => redirects.push(url),
      },
    };
    globalThis.fetch = async () => Response.json({ error: { message: "Session expired" } }, { status: 401 });
    const request = (options = {}) =>
      streaming
        ? apiNdjsonStream("/askme-with-ai/analyst/stream", { onRecord: () => {}, ...options })
        : apiRequest("/insights", options);
    try {
      await assert.rejects(request(), (error) => error instanceof ApiError && error.status === 401);
      assert.deepEqual(redirects, ["/sign-in?next=%2Faskme-with-ai%2Fanalyst%3Fquestion%3Dq1"]);
      await assert.rejects(request({ signInOn401: false }), /Session expired/);
      assert.equal(redirects.length, 1);
    } finally {
      globalThis.fetch = originalFetch;
      globalThis.window = originalWindow;
    }
  });
}
