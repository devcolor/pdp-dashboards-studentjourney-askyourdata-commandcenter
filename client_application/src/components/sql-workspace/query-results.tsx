import { DataTable, type DataTableColumn } from "@/components/data-table";
import { describeQueryTiming, formatCellValue, type SqlQueryResult } from "@/lib/sql-workspace";

/** The top-line summary: what came back, a line per column, and any cautions. */
export function QuerySummary({ result }: { result: SqlQueryResult }) {
  return (
    <section className="flex flex-col gap-3 rounded-2xl border border-l-2 border-l-brand bg-card p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-[11px] font-semibold tracking-widest text-muted-foreground uppercase">Summary</p>
        <p className="text-xs text-muted-foreground">{describeQueryTiming(result)}</p>
      </div>
      <p className="font-medium">{result.summary}</p>
      {result.facts.length > 0 && (
        <ul className="flex list-disc flex-col gap-1 pl-5 text-sm text-muted-foreground">
          {result.facts.map((fact) => (
            <li key={fact}>{fact}</li>
          ))}
        </ul>
      )}
      {result.cautions.map((caution) => (
        <p
          key={caution}
          role="note"
          className="rounded-xl border border-dashed px-3 py-2 text-sm text-muted-foreground"
        >
          {caution}
        </p>
      ))}
    </section>
  );
}

/** The rows, scrolling inside a bordered box with the column names pinned on top. */
export function ResultsTable({ result }: { result: SqlQueryResult }) {
  if (result.row_count === 0) {
    return <p className="rounded-2xl border border-dashed p-6 text-center text-sm text-muted-foreground">No rows.</p>;
  }
  const columns: DataTableColumn<unknown[]>[] = result.columns.map((column, columnIndex) => ({
    id: column.name,
    label: column.name,
    isNumber: column.kind === "number",
    headerClassName: "font-mono text-xs whitespace-nowrap",
    renderCell: (row) => formatCellValue(row[columnIndex]),
  }));
  return <DataTable columns={columns} rows={result.rows} className="max-h-[60svh]" />;
}
