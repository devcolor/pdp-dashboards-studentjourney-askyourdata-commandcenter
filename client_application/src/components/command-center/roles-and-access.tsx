"use client";

import { DataTable, type DataTableColumn } from "@/components/data-table";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";

import { type Access, type AccessArea, type AreaAccess, fetchAccess, roleLabels } from "@/services/command-center";

/**
 * Command Center › Roles & Access: one row per area, in the sidebar's order and under its groups, one column per role,
 * from the list the app's access checks read.
 */
export function RolesAndAccess() {
  const { resource, retry } = useApiResource(fetchAccess);
  if (resource.status === "loading")
    return <Skeleton className="h-72 w-full rounded-2xl" aria-busy="true" aria-label="Loading Roles & Access" />;
  if (resource.status === "error")
    return (
      <LoadError
        title="Roles & Access couldn't load."
        message={resource.message}
        onRetry={retry}
        className="min-h-72 rounded-2xl border p-6"
      />
    );
  return <AccessView access={resource.data} />;
}

/** A group's name on a row of its own, above its areas, or one area. */
type Row = { heading: string } | AccessArea;

/**
 * The areas, with a heading row before each group's first, unless the row just above is the group's own area (Command
 * Center, above User Profile Settings).
 */
function withGroupHeadings(areas: AccessArea[]): Row[] {
  return areas.flatMap((area, index): Row[] => {
    const above = areas[index - 1];
    if (!area.group || area.group === above?.group || area.group === above?.area) return [area];
    return [{ heading: area.group }, area];
  });
}

/** Each sidebar group's top row, a heading or an area of its own, in one style; the areas in a group indented under it. */
const TOP_LEVEL = "text-base font-semibold";

function AccessView({ access }: { access: Access }) {
  const columns: DataTableColumn<Row>[] = [
    {
      id: "area",
      label: "Area",
      renderCell: (row) =>
        "heading" in row ? (
          <span className={TOP_LEVEL}>{row.heading}</span>
        ) : (
          <span className={row.group ? "pl-6 font-medium" : TOP_LEVEL}>{row.area}</span>
        ),
    },
    ...access.roles.map((role): DataTableColumn<Row> => ({
      id: role.name,
      label: roleLabels[role.name],
      renderCell: (row) => ("heading" in row ? null : <AccessMark access={row.access[role.name]} />),
    })),
  ];
  return (
    <div className="flex flex-col gap-6">
      <p className="max-w-3xl text-sm text-muted-foreground">
        A person can use whatever any of their roles allows. Askme with AI, which opens Askme Analyst and Askme What-If,
        is also given per person, in AI Settings.
      </p>
      <DataTable columns={columns} rows={withGroupHeadings(access.areas)} />
      <dl className="grid max-w-5xl gap-4 @xl:grid-cols-2">
        {access.roles.map((role) => (
          <div key={role.name} className="flex flex-col gap-1 rounded-2xl border p-4">
            <dt className="font-medium">{roleLabels[role.name]}</dt>
            <dd className="text-sm text-muted-foreground">{role.description}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** A solid dot where a role has access, a faint ring where it doesn't. */
const hasDot = <span aria-hidden className="size-2.5 shrink-0 rounded-full bg-foreground" />;

function AccessMark({ access }: { access: AreaAccess }) {
  switch (access.level) {
    case "yes":
      return (
        <span className="inline-flex items-center">
          {hasDot}
          <span className="sr-only">Yes</span>
        </span>
      );
    case "no":
      return (
        <span className="inline-flex items-center">
          <span aria-hidden className="size-2.5 rounded-full border border-muted-foreground/40" />
          <span className="sr-only">No</span>
        </span>
      );
    case "to-decide":
      return <span className="text-xs text-muted-foreground">To decide</span>;
    // Given per person: a filled dot when the role has it by default, a ring when only once given.
    case "per-person":
      return (
        <span className="inline-flex items-center gap-2 text-xs text-muted-foreground">
          {access.detail === "By default" ? (
            hasDot
          ) : (
            <span aria-hidden className="size-2.5 shrink-0 rounded-full border border-foreground" />
          )}
          {access.detail}
        </span>
      );
    case "part":
      return (
        <span className="inline-flex items-center gap-2">
          {hasDot}
          {access.detail}
        </span>
      );
  }
}
