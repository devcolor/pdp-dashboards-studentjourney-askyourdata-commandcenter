/** The Analyst Workspace's SQL shapes, mirroring server_application/app/schemas/sql_workspace.py, and its helpers. */

type SqlResultColumn = { name: string; kind: "number" | "text" | "boolean" | "empty" };

export type SqlQueryResult = {
  columns: SqlResultColumn[];
  rows: unknown[][];
  row_count: number;
  truncated: boolean;
  elapsed_ms: number;
  summary: string;
  facts: string[];
  cautions: string[];
};

/** A hidden column is listed so analysts know it exists, but the view leaves it out: it can't be selected. */
type SqlSchemaColumn = { name: string; type: string; hidden?: boolean };

export type SqlSchemaTable = { name: string; description: string; columns: SqlSchemaColumn[] };

export type SqlSchema = { tables: SqlSchemaTable[]; row_limit: number; timeout_seconds: number };

/** One page of a view's rows as stored (Analyst Workspace › Table Explorer). */
export type SqlTableRows = {
  table: string;
  description: string;
  columns: SqlSchemaTable["columns"];
  rows: unknown[][];
  total_rows: number;
  page: number;
  page_count: number;
  page_size: number;
  sort: string;
  descending: boolean;
};

const NUMBER_TYPES = new Set(["integer", "bigint", "smallint", "numeric", "real", "double precision"]);

/** Whether a PostgreSQL column type holds numbers, to right-align it. */
export function isNumberType(type: string): boolean {
  return NUMBER_TYPES.has(type);
}

type ExampleQuery = { title: string; sql: string };

/** Starting points that show a join, a breakdown, a trend and course enrollments. */
export const EXAMPLE_QUERIES: ExampleQuery[] = [
  {
    title: "Persistence by organization",
    sql: `SELECT o.name AS organization,
       count(*) AS students,
       round(avg(r.persisted_next_year::int) * 100) AS persistence_pct
FROM ar_cohort_records r
JOIN organizations o ON o.code = r.organization
GROUP BY o.name
ORDER BY students DESC;`,
  },
  {
    title: "Gateway completion by course modality",
    sql: `SELECT course_modality,
       count(*) AS students,
       round(avg(completed_gateway_math_year_1::int) * 100) AS gateway_math_pct,
       round(avg(completed_gateway_english_year_1::int) * 100) AS gateway_english_pct
FROM ar_cohort_records
WHERE organization = 'EXAMPLE_B'
GROUP BY course_modality
ORDER BY students DESC;`,
  },
  {
    title: "Credit completion by cohort",
    sql: `SELECT cohort_year,
       count(*) AS students,
       round(sum(credits_earned_year_1) / sum(credits_attempted_year_1) * 100) AS credit_completion_pct
FROM ar_cohort_records
WHERE organization = 'EXAMPLE_A'
GROUP BY cohort_year
ORDER BY cohort_year;`,
  },
  {
    title: "Course enrollments by course",
    sql: `SELECT course_name,
       count(*) AS enrollments,
       round(sum(number_of_credits_earned)::numeric / nullif(sum(number_of_credits_attempted), 0)::numeric * 100) AS credit_completion_pct
FROM course_enrollments
WHERE organization = 'EXAMPLE_B'
GROUP BY course_name
ORDER BY enrollments DESC;`,
  },
  {
    title: "Course enrollments by delivery method",
    sql: `SELECT CASE delivery_method
         WHEN 'F' THEN 'On campus'
         WHEN 'O' THEN 'Online'
         WHEN 'H' THEN 'Hybrid'
         ELSE 'Unknown'
       END AS delivery,
       count(*) AS enrollments,
       round(sum(number_of_credits_earned)::numeric / nullif(sum(number_of_credits_attempted), 0)::numeric * 100) AS credit_completion_pct
FROM course_enrollments
WHERE organization = 'EXAMPLE_B'
GROUP BY delivery
ORDER BY enrollments DESC;`,
  },
  {
    title: "Course enrollments by term",
    sql: `SELECT academic_year,
       academic_term,
       count(*) AS enrollments,
       round(sum(number_of_credits_earned)::numeric / nullif(sum(number_of_credits_attempted), 0)::numeric * 100) AS credit_completion_pct
FROM course_enrollments
WHERE organization = 'EXAMPLE_B'
GROUP BY academic_year, academic_term
ORDER BY academic_year, academic_term;`,
  },
  {
    title: "Cohort memberships by term",
    sql: `SELECT cohort,
       cohort_term,
       count(*) AS students,
       round(avg(retention::int) * 100) AS retention_pct
FROM cohort_memberships
GROUP BY cohort, cohort_term
ORDER BY cohort, cohort_term;`,
  },
  {
    title: "Institution events",
    sql: `SELECT organization,
       event_type,
       name,
       start_date,
       end_date
FROM institution_events
ORDER BY start_date;`,
  },
  {
    title: "Organizations",
    sql: `SELECT code,
       name
FROM organizations
ORDER BY name;`,
  },
  {
    title: "Student attributes by type",
    sql: `SELECT attribute_key,
       attribute_value,
       count(*) AS students
FROM student_attributes
GROUP BY attribute_key, attribute_value
ORDER BY attribute_key, students DESC;`,
  },
];

/**
 * How a cell reads in a results table: blanks as "—", true/false as Yes/No, numbers with separators from 10,000 up,
 * so years (2020) and other four-digit codes read as written.
 */
export function formatCellValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") {
    return value.toLocaleString(undefined, { maximumFractionDigits: 2, useGrouping: Math.abs(value) >= 10_000 });
  }
  return String(value);
}

/** ⌘↵ / Ctrl+↵ runs the query, as in most SQL editors. */
export function isRunQueryShortcut(event: { key: string; metaKey: boolean; ctrlKey: boolean }): boolean {
  return event.key === "Enter" && (event.metaKey || event.ctrlKey);
}

/** "214 rows · 38 ms" under the results. */
export function describeQueryTiming(result: SqlQueryResult): string {
  return `${result.row_count.toLocaleString()}${result.truncated ? "+" : ""} rows · ${result.elapsed_ms} ms`;
}

/** How the workspace keeps to FERPA's spirit, shown beside the editor. Enforced by the database and API. */
export const FERPA_SAFEGUARDS = [
  {
    title: "No student identifiers",
    body: "Queries see views without student keys or ids; raw tables are out of reach.",
  },
  { title: "Read-only", body: "Every query runs in a read-only transaction and is rolled back. Nothing can change." },
  {
    title: "Small groups flagged",
    body: "Counts under 10 students carry a caution not to share them outside the college.",
  },
  { title: "Bounded", body: "One SELECT at a time, 500 rows and 5 seconds at most." },
];
