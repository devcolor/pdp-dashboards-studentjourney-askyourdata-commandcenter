"use client";

import { useCallback } from "react";

import { getCollege, toUploadCode } from "@/content/colleges";
import { type Resource, useApiResource } from "@/hooks/use-api-resource";
import { useCollege } from "@/hooks/use-college";
import type { SqlSchema } from "@/lib/sql-workspace";
import { fetchSqlSchema } from "@/services/sql-workspace";

/** The college whose views the SQL Playground or Table Explorer lists: the one chosen in the college selector. */
export type SchemaCollege = {
  /** As the SQL pages send it (example_a), or null until the browser's remembered choice is read. */
  code: string | null;
  /** Its name, e.g. Example College A. */
  name: string | null;
};

type LoadedSchema = { college: string; schema: SqlSchema };

/**
 * The views the chosen college's analyst works with: its own datasets and the shared ones, never another
 * college's. Nothing is asked for until the college is known.
 */
export function useCollegeSchema() {
  const { college: chosen } = useCollege();
  const college = chosen ? toUploadCode(chosen) : null;

  const loadSchema = useCallback(
    (): Promise<LoadedSchema> =>
      college ? fetchSqlSchema(college).then((schema) => ({ college, schema })) : new Promise<never>(() => {}),
    [college],
  );
  const { resource: loaded, retry: retrySchema } = useApiResource(loadSchema);

  const schemaCollege: SchemaCollege = { code: college, name: chosen ? getCollege(chosen).name : null };
  return { college: schemaCollege, schema: currentSchema(loaded, college), retrySchema };
}

function currentSchema(loaded: Resource<LoadedSchema>, college: string | null): Resource<SqlSchema> {
  if (loaded.status !== "success") return loaded;
  // Until the new college's views arrive, the last college's are still held; they'd list the wrong views.
  return loaded.data.college === college ? { status: "success", data: loaded.data.schema } : { status: "loading" };
}
