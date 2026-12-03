import { apiRequest } from "@/lib/api-client";
import type { SqlQueryResult, SqlSchema, SqlTableRows } from "@/lib/sql-workspace";

export const sqlQueryPath = "/sql/query";
export const sqlSchemaPath = "/sql/schema";
export const sqlTableRowsPath = "/sql/tables/{name}/rows";

/** Run one read-only query. The API rejects anything that isn't SELECT or WITH, and errors say why. */
export function runSqlQuery(sql: string): Promise<SqlQueryResult> {
  return apiRequest<SqlQueryResult>(sqlQueryPath, { method: "POST", json: { sql }, cache: "no-store" });
}

/**
 * The views an analyst can query, with their columns, row limit and time limit. Given a college code, only its own
 * views and the shared ones.
 */
export function fetchSqlSchema(college?: string): Promise<SqlSchema> {
  const query = college ? `?${new URLSearchParams({ college })}` : "";
  return apiRequest<SqlSchema>(`${sqlSchemaPath}${query}`, { cache: "no-store" });
}

type TableRowsRequest = { table: string; college: string; page: number; sort: string | null; descending: boolean };

/** One page of a view's rows, read-only. The API opens only the views in the college's list. */
export function fetchTableRows({ table, college, page, sort, descending }: TableRowsRequest): Promise<SqlTableRows> {
  const query = new URLSearchParams({ college, page: String(page), descending: String(descending) });
  if (sort) query.set("sort", sort);
  const path = sqlTableRowsPath.replace("{name}", encodeURIComponent(table));
  return apiRequest<SqlTableRows>(`${path}?${query}`, { cache: "no-store" });
}
