"use client";

import { ArrowDown, ArrowUp, EyeOff, Table2 } from "lucide-react";

import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { DataTable, type DataTableColumn } from "@/components/data-table";
import { LoadError } from "@/components/load-error";
import { Pager } from "@/components/pager";
import { Pill } from "@/components/pill";
import { Skeleton } from "@/components/ui/skeleton";
import { useTableExplorer } from "@/hooks/use-table-explorer";
import { formatCellValue, isNumberType, type SqlTableRows } from "@/lib/sql-workspace";
import { cn } from "@/lib/utils";

type ExplorerState = ReturnType<typeof useTableExplorer>;

/**
 * The tables a college's analyst can read, opened like a database browser: what's stored, page by page. Read-only:
 * the server runs each page as the analyst role, in a read-only transaction, so raw tables can't be opened.
 */
export function TableExplorer() {
  const browser = useTableExplorer();
  const { schema } = browser;

  return (
    <div className="grid gap-4 @4xl:grid-cols-[18rem_minmax(0,1fr)]">
      <TableList browser={browser} />
      <div className="flex min-w-0 flex-col gap-3">
        {schema.status === "error" && (
          <LoadError
            title="The tables couldn't load."
            message={schema.message}
            onRetry={browser.retrySchema}
            className="rounded-2xl border p-6"
          />
        )}
        {schema.status === "success" && <TableRows browser={browser} />}
        {schema.status === "loading" && <Skeleton className="h-96 rounded-2xl" />}
      </div>
    </div>
  );
}

function TableRows({ browser }: { browser: ExplorerState }) {
  if (browser.tables.length === 0) {
    return (
      <p className="rounded-2xl border border-dashed p-6 text-center text-sm text-muted-foreground">
        No tables for this college yet.
      </p>
    );
  }
  // After a switch of college, the last table's page is still held until the new one arrives.
  const isStale = browser.rows.status === "success" && browser.rows.data.table !== browser.table;
  return (
    <>
      {(browser.rows.status === "loading" || isStale) && <Skeleton className="h-96 rounded-2xl" />}
      {browser.rows.status === "error" && (
        <LoadError
          title="This table couldn't load."
          message={browser.rows.message}
          onRetry={browser.retryRows}
          className="rounded-2xl border p-6"
        />
      )}
      {browser.rows.status === "success" && !isStale && <TablePage browser={browser} page={browser.rows.data} />}
    </>
  );
}

function TableList({ browser }: { browser: ExplorerState }) {
  return (
    <nav aria-label="Tables" className="flex flex-col gap-2 self-start rounded-2xl border bg-card p-4">
      <ChosenCollegeNote lead="Tables for" collegeName={browser.college.name} />
      <h2 className="mt-2 text-sm font-semibold">Tables</h2>
      <p className="text-xs text-muted-foreground">
        What&rsquo;s stored, as an analyst can read it: the college&rsquo;s own and the shared tables. Hidden columns
        are marked and show no values; names and emails are masked.
      </p>
      {browser.schema.status === "loading" && <Skeleton className="h-48 rounded-xl" />}
      <ul className="mt-1 flex flex-col gap-1">
        {browser.tables.map((table) => (
          <li key={table.name}>
            <button
              type="button"
              onClick={() => browser.openTable(table.name)}
              aria-current={table.name === browser.table ? "true" : undefined}
              className={cn(
                "flex w-full items-center gap-2 rounded-xl px-2 py-1.5 text-left font-mono text-[13px] hover:bg-muted",
                "[overflow-wrap:anywhere]",
                table.name === browser.table && "bg-muted font-medium",
              )}
            >
              <Table2 className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
              {table.name}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function TablePage({ browser, page }: { browser: ExplorerState; page: SqlTableRows }) {
  const columns: DataTableColumn<unknown[]>[] = page.columns.map((column, columnIndex) => ({
    id: column.name,
    label: column.hidden ? (
      <HiddenHeader column={column.name} />
    ) : (
      <SortButton browser={browser} page={page} column={column.name} />
    ),
    isNumber: !column.hidden && isNumberType(column.type),
    headerClassName: "font-mono text-xs whitespace-nowrap",
    renderCell: (row) =>
      column.hidden ? <span className="text-muted-foreground italic">hidden</span> : formatCellValue(row[columnIndex]),
  }));
  const firstRow = page.total_rows === 0 ? 0 : (page.page - 1) * page.page_size + 1;
  const lastRow = Math.min(page.page * page.page_size, page.total_rows);

  return (
    <>
      <div className="flex flex-col gap-2 rounded-2xl border bg-card p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="mr-auto font-mono text-sm font-semibold">{page.table}</h2>
          <Pill variant="solid">Read-only</Pill>
          <Pill>As stored in the database</Pill>
          <Pill>{page.total_rows.toLocaleString()} rows</Pill>
        </div>
        {page.description && <p className="text-xs text-muted-foreground">{page.description}</p>}
      </div>
      {page.rows.length === 0 ? (
        <p className="rounded-2xl border border-dashed p-6 text-center text-sm text-muted-foreground">No rows yet.</p>
      ) : (
        <DataTable columns={columns} rows={page.rows} density="compact" className="max-h-[65svh]" />
      )}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>
          Rows {firstRow.toLocaleString()}–{lastRow.toLocaleString()} of {page.total_rows.toLocaleString()}
        </span>
        <Pager page={page.page} pageCount={page.page_count} onPageChange={browser.setPage} />
      </div>
    </>
  );
}

/** A hidden column's header: it can't be sorted, because the server never reads its values. */
function HiddenHeader({ column }: { column: string }) {
  return (
    <span className="inline-flex items-center gap-1 opacity-70" title="Hidden: it can't be selected or sorted">
      {column}
      <EyeOff aria-hidden className="size-3" />
      <span className="sr-only">(hidden)</span>
    </span>
  );
}

/** A column header that sorts by it; the sorted one shows which way. */
function SortButton({ browser, page, column }: { browser: ExplorerState; page: SqlTableRows; column: string }) {
  const isSorted = page.sort === column;
  const Arrow = page.descending ? ArrowDown : ArrowUp;
  return (
    <button
      type="button"
      onClick={() => browser.sortBy(column)}
      className="inline-flex items-center gap-1 hover:underline"
      aria-label={`Sort by ${column}`}
    >
      {column}
      {isSorted && <Arrow aria-hidden className="size-3" />}
    </button>
  );
}
