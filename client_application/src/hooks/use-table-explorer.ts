"use client";

import { useCallback, useState } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import { useCollegeSchema } from "@/hooks/use-college-schema";
import { fetchTableRows } from "@/services/sql-workspace";

type Sort = { column: string | null; descending: boolean };

/** The chosen college's views, the one open, and its page and sort. Each change reads that page again. */
export function useTableExplorer() {
  const { college: schemaCollege, schema, retrySchema } = useCollegeSchema();
  const [chosenTable, setChosenTable] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<Sort>({ column: null, descending: false });
  const college = schemaCollege.code;

  // The table may change with the college, so its page and sort start over.
  const [pagedCollege, setPagedCollege] = useState(college);
  if (pagedCollege !== college) {
    setPagedCollege(college);
    setPage(1);
    setSort({ column: null, descending: false });
  }

  const tables = schema.status === "success" ? schema.data.tables : [];
  // The table chosen, while the college's list holds it; otherwise, as at first, the list's first.
  const table = tables.some(({ name }) => name === chosenTable) ? chosenTable : (tables[0]?.name ?? null);

  const loadRows = useCallback(
    () =>
      table && college
        ? fetchTableRows({ table, college, page, sort: sort.column, descending: sort.descending })
        : new Promise<never>(() => {}),
    [table, college, page, sort],
  );
  const { resource: rows, retry: retryRows } = useApiResource(loadRows);

  return {
    college: schemaCollege,
    schema,
    retrySchema,
    tables,
    table,
    openTable: (name: string) => {
      setChosenTable(name);
      setPage(1);
      setSort({ column: null, descending: false });
    },
    rows,
    retryRows,
    page,
    setPage,
    sort,
    /** Sort by a column; choosing the same one again flips the order. */
    sortBy: (column: string) => {
      setSort((current) =>
        current.column === column ? { column, descending: !current.descending } : { column, descending: false },
      );
      setPage(1);
    },
  };
}
