import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type DataTableColumn<Row> = {
  id: string;
  /** Text, or a control such as a sort button. */
  label: ReactNode;
  isNumber?: boolean;
  /** Its longest values take two lines when the table is short of room. */
  mayWrap?: boolean;
  headerClassName?: string;
  renderCell: (row: Row) => ReactNode;
};

const DENSITY_CLASSES = {
  comfortable: { table: "text-sm", header: "px-4", cell: "px-4" },
  compact: { table: "text-xs", header: "px-1.5 first:pl-3 last:pr-3", cell: "px-1.5 first:pl-3 last:pr-3" },
};

/** Rows in a bordered box that scrolls both ways, under a black or white header row that stays in view. */
export function DataTable<Row>({
  columns,
  rows,
  density = "comfortable",
  className,
}: {
  columns: DataTableColumn<Row>[];
  rows: Row[];
  density?: keyof typeof DENSITY_CLASSES;
  className?: string;
}) {
  const classes = DENSITY_CLASSES[density];
  return (
    <div className={cn("overflow-auto rounded-2xl border bg-card", className)}>
      <table className={cn("w-full tabular-nums", classes.table)}>
        <thead className="sticky top-0 bg-foreground text-background">
          <tr>
            {columns.map((column) => (
              <th
                key={column.id}
                scope="col"
                className={cn(
                  "py-2.5 align-bottom font-medium",
                  classes.header,
                  column.isNumber ? "text-right" : "text-left",
                  column.headerClassName,
                )}
              >
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map((row, rowIndex) => (
            <tr key={rowIndex} className="transition-colors hover:bg-brand/[0.05]">
              {columns.map((column) => (
                <td
                  key={column.id}
                  className={cn(
                    "py-2",
                    classes.cell,
                    column.isNumber && "text-right",
                    column.mayWrap ? "min-w-28" : "whitespace-nowrap",
                  )}
                >
                  {column.renderCell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
