import { apiRequest } from "@/lib/api-client";
import type { UploadLog, UploadOptions, UploadReport } from "@/lib/uploads";

export const uploadOptionsPath = "/uploads/options";
export const uploadsPath = "/uploads";

/** A 10 MB file can take a while on a slow connection, so an upload gets longer than the usual 10 seconds. */
const UPLOAD_TIMEOUT_MS = 60_000;

/** The colleges and datasets an upload can be for, with each dataset's columns. */
export function fetchUploadOptions(): Promise<UploadOptions> {
  return apiRequest<UploadOptions>(uploadOptionsPath, { cache: "no-store" });
}

/** The latest `limit` uploads, newest first, with how many there are in all. */
/** The latest `limit` uploads of one college (lower case, e.g. "example_b"), newest first. */
export function fetchUploadLog(limit: number, college: string): Promise<UploadLog> {
  const query = new URLSearchParams({ limit: String(limit), college });
  return apiRequest<UploadLog>(`${uploadsPath}?${query}`, { cache: "no-store" });
}

/**
 * Send one CSV for a college and dataset: checked, and if it passes, loaded and filed, with `uploadedBy` as who
 * uploaded it. The report comes back either way.
 */
export function uploadCollegeFile(
  college: string,
  dataset: string,
  file: File,
  uploadedBy: string,
): Promise<UploadReport> {
  const form = new FormData();
  form.set("college", college);
  form.set("dataset", dataset);
  form.set("file", file);
  form.set("uploaded_by", uploadedBy);
  return apiRequest<UploadReport>(uploadsPath, { method: "POST", form, timeoutMs: UPLOAD_TIMEOUT_MS });
}
