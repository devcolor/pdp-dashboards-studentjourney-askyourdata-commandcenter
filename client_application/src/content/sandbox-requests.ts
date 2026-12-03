/** Quick picks for the sandbox's API explorer. Add or edit them here; every endpoint is listed automatically. */

export type EndpointParam = {
  name: string;
  location: "path" | "query";
  required: boolean;
  defaultValue: string;
};

export type ExplorerRequest = {
  id: string;
  label: string;
  method: string;
  /** Relative to the API base URL. May hold {placeholders} for path params. */
  path: string;
  body?: unknown;
  /** What this request does. */
  note: string;
  params?: EndpointParam[];
};

export const presetRequests: ExplorerRequest[] = [
  {
    id: "student-profile",
    label: "Student Overview",
    method: "GET",
    path: "/dashboards/student-profile",
    note: "A dashboard's stat tiles and panels, here for every student in the synthetic data.",
  },
  {
    id: "gateway",
    label: "Gateway courses",
    method: "GET",
    path: "/dashboards/student-support-gateway-courses",
    note: "One dashboard for one college: its stat tiles and panels, filtered by a query parameter.",
    params: [{ name: "organization", location: "query", required: false, defaultValue: "EXAMPLE_B" }],
  },
  {
    id: "sql",
    label: "SQL query",
    method: "POST",
    path: "/sql/query",
    body: { sql: "SELECT * FROM organizations LIMIT 5" },
    note: "Runs a read-only query from the SQL Workspace and returns its columns and rows.",
  },
  {
    id: "not-found",
    label: "Unknown endpoint",
    method: "GET",
    path: "/does-not-exist",
    note: "How the API answers a missing endpoint: a 404 in the standard error shape.",
  },
  {
    id: "invalid",
    label: "Invalid request",
    method: "GET",
    path: "/dashboards/student-profile",
    note: "How the API answers bad input: a 422 listing each field's problem.",
    params: [{ name: "cohort_year", location: "query", required: false, defaultValue: "not-a-year" }],
  },
];
