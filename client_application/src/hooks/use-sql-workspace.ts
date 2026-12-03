"use client";

import { useState } from "react";

import { useCollegeSchema } from "@/hooks/use-college-schema";
import { describeError } from "@/lib/errors";
import { EXAMPLE_QUERIES, isRunQueryShortcut, type SqlQueryResult } from "@/lib/sql-workspace";
import { runSqlQuery } from "@/services/sql-workspace";

type QueryRun =
  | { status: "idle" }
  | { status: "running" }
  | { status: "success"; result: SqlQueryResult }
  | { status: "error"; message: string };

/** The worksheet: the chosen college's views, the SQL being written, running it, and the last result. */
export function useSqlWorkspace() {
  const [sql, setSql] = useState(EXAMPLE_QUERIES[0].sql);
  const [queryRun, setQueryRun] = useState<QueryRun>({ status: "idle" });
  const { college, schema, retrySchema } = useCollegeSchema();

  async function runQuery() {
    if (!sql.trim() || queryRun.status === "running") return;
    setQueryRun({ status: "running" });
    try {
      setQueryRun({ status: "success", result: await runSqlQuery(sql) });
    } catch (error) {
      setQueryRun({ status: "error", message: describeError(error) });
    }
  }

  return {
    sql,
    setSql,
    queryRun,
    college,
    schema,
    retrySchema,
    runQuery,
    runOnShortcut: (event: React.KeyboardEvent) => {
      if (!isRunQueryShortcut(event)) return;
      event.preventDefault();
      void runQuery();
    },
  };
}
