import { afterEach, describe, expect, test } from "bun:test";

import { toUploadCode } from "@/content/colleges";
import { fetchSqlSchema, fetchTableRows } from "@/services/sql-workspace";
import { fetchUploadLog, uploadCollegeFile } from "@/services/uploads";

type Sent = { url: string; body: unknown };

/** Requests go to the app's own /api/v1 (a path; next.config.ts forwards it), so reading one needs an origin. */
const ORIGIN = "http://localhost";

const realFetch = globalThis.fetch;

/** Answers every request with an empty JSON object and keeps what was sent. */
function recordRequests(): Sent[] {
  const sent: Sent[] = [];
  globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
    sent.push({ url: String(url), body: init?.body });
    return new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  return sent;
}

afterEach(() => {
  globalThis.fetch = realFetch;
});

describe("the upload and SQL requests send the chosen college in lower case", () => {
  test("the SQL pages ask for the chosen college's views", async () => {
    const sent = recordRequests();
    await fetchSqlSchema(toUploadCode("EXAMPLE_B"));
    expect(new URL(sent[0].url, ORIGIN).searchParams.get("college")).toBe("example_b");
  });

  test("Table Explorer reads a table as the chosen college", async () => {
    const sent = recordRequests();
    await fetchTableRows({ table: "students", college: toUploadCode("MOCK"), page: 1, sort: null, descending: false });
    expect(new URL(sent[0].url, ORIGIN).searchParams.get("college")).toBe("mock");
  });

  test("an upload is sent for the chosen college", async () => {
    const sent = recordRequests();
    const file = new File(["Student_GUID\n"], "attendance.csv", { type: "text/csv" });
    await uploadCollegeFile(toUploadCode("EXAMPLE_A"), "example_a_class_attendance", file, "Tester");
    expect((sent[0].body as FormData).get("college")).toBe("example_a");
  });

  test("the upload history asks for the chosen college's uploads only", async () => {
    const sent = recordRequests();
    await fetchUploadLog(5, toUploadCode("EXAMPLE_B"));
    const query = new URL(sent[0].url, ORIGIN).searchParams;
    expect(query.get("college")).toBe("example_b");
    expect(query.get("limit")).toBe("5");
  });
});
