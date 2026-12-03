/** Upload shapes, mirroring server_application/app/schemas/college_uploads.py, and their helpers. */

import { humanizeKey } from "@/lib/utils";

type UploadCollege = { code: string; name: string };

export type UploadColumn = {
  name: string;
  description: string;
  required: boolean;
  type: "text" | "integer" | "decimal" | "date" | "datetime";
  pattern: string | null;
  /** The pattern in words, shown instead of the expression. */
  pattern_description: string | null;
  allowed_values: string[] | null;
  /** Set when a cell holds several options, such as ";". */
  separator: string | null;
  minimum: number | null;
  maximum: number | null;
};

export type UploadDataset = {
  key: string;
  description: string;
  columns: UploadColumn[];
  unique_key: string[];
  /** What one row is, in words: "One row per student per assessment." */
  grain: string | null;
  /** The college whose dataset it is (example_a for example_a_class_attendance), or null for one any college uploads. */
  college: string | null;
};

export type UploadOptions = { colleges: UploadCollege[]; datasets: UploadDataset[]; max_bytes: number };

/** One kind of problem: what's wrong (message), why it matters, how to fix it, and the rows it's on. */
export type UploadIssue = {
  rule: string;
  column: string | null;
  message: string;
  why: string;
  fix: string;
  count: number;
  rows: number[];
};

type UploadMatch = { student_ids: number; matched: number; rate: number };

export type UploadReport = {
  upload_id: string | null;
  college: string;
  dataset: string;
  file_name: string;
  row_count: number;
  columns: string[];
  passed: boolean;
  loaded: boolean;
  loaded_rows: number;
  errors: UploadIssue[];
  warnings: UploadIssue[];
  match: UploadMatch | null;
  stored_as: string | null;
  replaced_existing: boolean;
  next_step: string;
};

export type UploadLogEntry = {
  id: string;
  college: string;
  dataset: string;
  file_name: string;
  row_count: number;
  passed: boolean;
  loaded: boolean;
  error_count: number;
  warning_count: number;
  /** Who uploaded it: null until the app has sign-in; "seed" for the samples mise run api:seed sends. */
  uploaded_by: string | null;
  uploaded_at: string;
};

/** How the log names who uploaded a file, until sign-in gives real names. */
export function describeUploader(uploadedBy: string | null): string {
  if (uploadedBy === "seed") return "Sample data (seed)";
  return uploadedBy ?? "Not signed in";
}

/**
 * The latest uploads, and `total`: how many the log holds in all. ready is false when the log's table doesn't
 * exist yet; message then says why and how to fix it.
 */
export type UploadLog = { items: UploadLogEntry[]; total: number; ready: boolean; message: string | null };

/** The upload history shows this many at first, then opens to LOG_OPENED, then adds LOG_STEP at a time. */
export const LOG_FIRST = 5;
export const LOG_OPENED = 20;
const LOG_STEP = 20;

/** How many entries to ask for next, after showing `shown`. */
export function nextLogLimit(shown: number): number {
  return shown < LOG_OPENED ? LOG_OPENED : shown + LOG_STEP;
}

/** The datasets a college can upload: its own, and the ones any college uploads. */
export function datasetsFor(datasets: UploadDataset[], college: string | null): UploadDataset[] {
  return datasets.filter((dataset) => dataset.college === null || dataset.college === college);
}

/** A dataset's name without its college's prefix: "Class attendance" for example_a_class_attendance. */
export function datasetLabel(key: string, college: string | null): string {
  return humanizeKey(college && key.startsWith(`${college}_`) ? key.slice(college.length + 1) : key);
}

function describeRange(column: UploadColumn): string | null {
  const { minimum, maximum } = column;
  if (minimum !== null && maximum !== null) return `${minimum} to ${maximum}`;
  if (minimum !== null) return `${minimum} or more`;
  if (maximum !== null) return `${maximum} or less`;
  return null;
}

const TYPE_WORDS: Record<UploadColumn["type"], string | null> = {
  text: null,
  integer: "whole number",
  decimal: "number",
  date: "date, YYYY-MM-DD",
  datetime: "date and time, YYYY-MM-DDTHH:MM",
};

/** What a column is checked against, in a few words: "whole number, 1 to 5", "one or more of: …", "a date". */
export function describeColumnRule(column: UploadColumn): string {
  const rules: string[] = [];
  const type = TYPE_WORDS[column.type];
  if (type) rules.push([type, describeRange(column)].filter(Boolean).join(", "));
  if (column.allowed_values) {
    const values = column.allowed_values.join(", ");
    rules.push(column.separator ? `one or more of: ${values}, separated by ${column.separator}` : `one of: ${values}`);
  }
  if (column.pattern) rules.push(column.pattern_description ?? `matches ${column.pattern}`);
  return rules.join(" · ") || "any text";
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** "Rows 3, 4, 9 and 12 more", from an issue's first rows and its count. */
export function describeIssueRows(issue: UploadIssue): string {
  if (issue.rows.length === 0) return issue.count > 1 ? `${issue.count} rows` : "";
  const more = issue.count - issue.rows.length;
  const listed = `${issue.rows.length === 1 && more === 0 ? "Row" : "Rows"} ${issue.rows.join(", ")}`;
  return more > 0 ? `${listed} and ${more.toLocaleString()} more` : listed;
}
