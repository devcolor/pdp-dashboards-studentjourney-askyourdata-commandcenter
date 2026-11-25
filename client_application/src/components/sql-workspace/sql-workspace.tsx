"use client";

import { Play, ShieldCheck } from "lucide-react";

import { LoadError } from "@/components/load-error";
import { Pill } from "@/components/pill";
import { ExampleQueries } from "@/components/sql-workspace/example-queries";
import { SchemaBrowser } from "@/components/sql-workspace/schema-browser";
import { QuerySummary, ResultsTable } from "@/components/sql-workspace/query-results";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useSqlWorkspace } from "@/hooks/use-sql-workspace";
import { FERPA_SAFEGUARDS } from "@/lib/sql-workspace";

/** A read-only SQL worksheet: the tables, an editor with examples, then a summary and the rows. */
export function SqlWorkspace() {
  const { sql, setSql, queryRun, college, schema, retrySchema, runQuery, runOnShortcut } = useSqlWorkspace();

  return (
    <div className="grid gap-4 @4xl:grid-cols-[18rem_minmax(0,1fr)]">
      <SchemaBrowser college={college} schema={schema} onRetry={retrySchema} />

      <div className="flex min-w-0 flex-col gap-4">
        <form
          className="flex flex-col gap-3 rounded-2xl border bg-card p-4"
          onSubmit={(event) => {
            event.preventDefault();
            void runQuery();
          }}
        >
          <div className="flex flex-wrap items-center gap-2">
            <Pill variant="solid">Read-only</Pill>
            {schema.status === "success" && (
              <>
                <Pill>{schema.data.row_limit} rows max</Pill>
                <Pill>{schema.data.timeout_seconds} s limit</Pill>
              </>
            )}
            <Pill>Synthetic data</Pill>
          </div>
          <ExampleQueries onPick={setSql} />
          <Textarea
            value={sql}
            onChange={(event) => setSql(event.target.value)}
            onKeyDown={runOnShortcut}
            rows={10}
            spellCheck={false}
            aria-label="SQL query"
            className="min-h-48 resize-y rounded-xl bg-muted/40 font-mono text-[13px] leading-relaxed"
          />
          <div className="flex items-center justify-between gap-3">
            <p className="text-xs text-muted-foreground">SELECT or WITH, one statement. ⌘↵ to run.</p>
            <Button type="submit" disabled={queryRun.status === "running"}>
              <Play />
              {queryRun.status === "running" ? "Running…" : "Run"}
            </Button>
          </div>
        </form>

        <details className="group rounded-2xl border bg-card px-4 py-3">
          <summary className="flex cursor-pointer list-none items-center gap-2 text-sm font-medium [&::-webkit-details-marker]:hidden">
            <ShieldCheck className="size-4 text-brand" aria-hidden />
            Built with FERPA in mind
            <span className="ml-auto text-xs font-normal text-muted-foreground group-open:hidden">How</span>
          </summary>
          <dl className="mt-3 grid gap-3 @2xl:grid-cols-2">
            {FERPA_SAFEGUARDS.map((safeguard) => (
              <div key={safeguard.title}>
                <dt className="text-sm font-medium">{safeguard.title}</dt>
                <dd className="text-sm text-muted-foreground">{safeguard.body}</dd>
              </div>
            ))}
          </dl>
        </details>

        {queryRun.status === "running" && <Skeleton className="h-40 rounded-2xl" />}
        {queryRun.status === "error" && (
          <LoadError
            title="The query didn't run."
            message={queryRun.message}
            onRetry={runQuery}
            className="rounded-2xl border p-6"
          />
        )}
        {queryRun.status === "success" && (
          <>
            <QuerySummary result={queryRun.result} />
            <ResultsTable result={queryRun.result} />
          </>
        )}
      </div>
    </div>
  );
}
