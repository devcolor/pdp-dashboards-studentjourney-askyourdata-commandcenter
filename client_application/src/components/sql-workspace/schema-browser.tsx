import { Table2 } from "lucide-react";

import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/ui/skeleton";
import type { Resource } from "@/hooks/use-api-resource";
import type { SchemaCollege } from "@/hooks/use-college-schema";
import type { SqlSchema, SqlSchemaTable } from "@/lib/sql-workspace";
import { cn } from "@/lib/utils";

/** PostgreSQL's long type names, as people usually write them, so column names keep the room. */
const SHORT_TYPES: Record<string, string> = {
  "character varying": "varchar",
  "timestamp with time zone": "timestamptz",
  "timestamp without time zone": "timestamp",
  "double precision": "float",
};

/** The chosen college's views, and the shared ones, each opening to its columns and types. */
export function SchemaBrowser({
  college,
  schema,
  onRetry,
}: {
  college: SchemaCollege;
  schema: Resource<SqlSchema>;
  onRetry: () => void;
}) {
  return (
    <aside aria-label="Tables" className="flex flex-col gap-2 self-start rounded-2xl border bg-card p-4">
      <ChosenCollegeNote lead="Views for" collegeName={college.name} />
      <h2 className="mt-2 text-sm font-semibold">Tables</h2>
      <p className="text-xs text-muted-foreground">
        Read-only views of the synthetic data: the college&rsquo;s own and the shared ones.
      </p>
      {schema.status === "loading" && <Skeleton className="h-48 rounded-xl" />}
      {schema.status === "error" && (
        <LoadError title="The tables couldn't load." message={schema.message} onRetry={onRetry} />
      )}
      {schema.status === "success" && <TableList tables={schema.data.tables} />}
    </aside>
  );
}

function TableList({ tables }: { tables: SqlSchemaTable[] }) {
  return (
    <ul className="mt-1 flex flex-col gap-1">
      {tables.map((table) => (
        <li key={table.name}>
          <details className="group rounded-xl open:bg-muted/50" open={tables.length < 3}>
            <summary className="flex cursor-pointer list-none items-center gap-2 rounded-xl px-2 py-1.5 font-mono text-[13px] hover:bg-muted [&::-webkit-details-marker]:hidden">
              <Table2 className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
              {table.name}
            </summary>
            <p className="px-2 pb-1 text-xs text-muted-foreground">{table.description}</p>
            <ul className="px-2 pb-2">
              {table.columns.map((column) => (
                <li key={column.name} className="flex items-baseline justify-between gap-3 py-0.5 font-mono text-xs">
                  {/* Long names wrap, at underscores where they can, rather than being cut off. */}
                  <span className={cn("min-w-0 [overflow-wrap:anywhere]", column.hidden && "text-muted-foreground")}>
                    {column.name}
                  </span>
                  <span
                    className="shrink-0 text-muted-foreground"
                    title={column.hidden ? "Hidden: it can't be selected" : column.type}
                  >
                    {column.hidden ? "hidden" : (SHORT_TYPES[column.type] ?? column.type)}
                  </span>
                </li>
              ))}
            </ul>
          </details>
        </li>
      ))}
    </ul>
  );
}
