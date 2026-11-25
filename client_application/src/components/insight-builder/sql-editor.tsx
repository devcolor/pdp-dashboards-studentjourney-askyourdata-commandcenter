"use client";

import { Textarea } from "@/components/ui/textarea";
import { COLLEGE_PLACEHOLDER, hasCollegePlaceholder } from "@/lib/insight-builder";
import type { InsightSql } from "@/services/insight-library";

/**
 * An insight's own SQL, for data the chart boxes don't cover. It previews beside the steps as it's typed; the server's
 * rules are listed here, and what it refuses is said under the query.
 */
export function SqlEditor({
  sql,
  onChange,
  problem,
}: {
  sql: InsightSql;
  onChange: (sql: InsightSql) => void;
  /** Why the server couldn't run it, if it couldn't. */
  problem: string | null;
}) {
  const hasCollege = hasCollegePlaceholder(sql.sql_query);
  return (
    <div className="flex flex-col gap-3">
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        The query
        <Textarea
          value={sql.sql_query}
          onChange={(event) => onChange({ ...sql, sql_query: event.target.value })}
          spellCheck={false}
          aria-invalid={Boolean(problem) || !hasCollege}
          aria-describedby="sql-rules sql-problem"
          className="min-h-48 font-mono text-xs font-normal"
        />
      </label>
      <ul id="sql-rules" className="flex flex-col gap-1 text-xs text-muted-foreground">
        <li>
          It must contain <code className="font-mono">{COLLEGE_PLACEHOLDER}</code> in the query itself, not in a comment
          or in quotes, where the college&rsquo;s code goes, so each college sees only its own rows
          {hasCollege ? " (found)." : " (not found yet)."}
        </li>
        <li>
          It must return a column named <code className="font-mono">x</code> and one named{" "}
          <code className="font-mono">value</code>; add <code className="font-mono">series</code> for a line or bar
          each.
        </li>
        <li>It reads the latest data, and only reads: it can&rsquo;t change anything.</li>
      </ul>
      {problem && (
        <p id="sql-problem" role="alert" className="rounded-xl border border-dashed p-3 text-sm">
          <span className="font-medium">Query failed:</span> {problem}
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        Drawn as {sql.kind}, with {sql.x_label.toLowerCase()} along the bottom, in{" "}
        {sql.unit === "%" ? "percent" : "students"}.{sql.fields.length > 0 && ` Fields used: ${sql.fields.join(", ")}.`}
      </p>
    </div>
  );
}
