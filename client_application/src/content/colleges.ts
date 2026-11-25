/**
 * The colleges the app can show, as the dashboards and the API's `organization` spell them. One college is chosen
 * at a time, in the college selector in the top bar; nothing combines colleges' data without their permission.
 */

export type CollegeCode = "EXAMPLE_A" | "EXAMPLE_B" | "MOCK";

/** The same colleges as Data Uploads and the SQL pages spell them: the server's upload and SQL code. */
export type UploadCode = "example_a" | "example_b" | "mock";

export type College = { code: CollegeCode; name: string; label: string; uploadCode: UploadCode };

/** In the selector's order. `label` is the longer name the filters and shared pages have always shown. */
export const colleges: College[] = [
  { code: "EXAMPLE_A", name: "Example College A", label: "Example College A", uploadCode: "example_a" },
  { code: "EXAMPLE_B", name: "Example College B", label: "Example College B", uploadCode: "example_b" },
  { code: "MOCK", name: "MockCollege", label: "MockCollege", uploadCode: "mock" },
];

/** Until someone chooses, every page shows MockCollege: no real college's view is the default. */
export const STARTING_COLLEGE: CollegeCode = "MOCK";

export function isCollegeCode(value: unknown): value is CollegeCode {
  return colleges.some((college) => college.code === value);
}

export function getCollege(code: CollegeCode): College {
  const college = colleges.find((candidate) => candidate.code === code);
  if (!college) throw new Error(`Unknown college: ${code}`);
  return college;
}

/** The chosen college as Data Uploads and the SQL pages send it to the server, e.g. EXAMPLE_A is example_a. */
export function toUploadCode(code: CollegeCode): UploadCode {
  return getCollege(code).uploadCode;
}
