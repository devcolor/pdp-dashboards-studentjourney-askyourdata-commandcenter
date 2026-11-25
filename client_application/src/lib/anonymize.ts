/**
 * Replace a CSV's real student IDs with anonymized ones, in the browser, so real IDs never leave this computer.
 *
 * The same hash as the college's script (normalized-data-model/tools/anonymize_ids.py): HMAC-SHA256 of the
 * trimmed ID, keyed by the trimmed key text, as the first 32 hex characters in capitals. Both turn KNOWN_ID, with
 * KNOWN_KEY, into KNOWN_ANSWER, so a file anonymized either way joins the other.
 */
import { formatCsv, parseCsv } from "@/lib/csv";

export const ANONYMIZED_COLUMN = "Student_GUID";
const ANONYMIZED_LENGTH = 32;

/** The test's example (test_anonymize_ids.py): this key and ID give this hash, in the script and here. */
export const KNOWN_KEY = "example-college-key";
export const KNOWN_ID = "0012345";
export const KNOWN_ANSWER = "C8FD71490B068CB1E4114FCDA11E441A";
const KEY_BYTES = 32;

const encoder = new TextEncoder();

function toHex(bytes: ArrayBuffer | Uint8Array): string {
  return Array.from(new Uint8Array(bytes), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** The college's key, ready to sign with. It can sign only: it can't be read back out. */
export function importKey(keyText: string): Promise<CryptoKey> {
  return crypto.subtle.importKey("raw", encoder.encode(keyText.trim()), { name: "HMAC", hash: "SHA-256" }, false, [
    "sign",
  ]);
}

export async function anonymizeId(key: CryptoKey, studentId: string): Promise<string> {
  const signature = await crypto.subtle.sign("HMAC", key, encoder.encode(studentId.trim()));
  return toHex(signature).slice(0, ANONYMIZED_LENGTH).toUpperCase();
}

/** A new random key, 64 hex characters, as the script's new-key makes. */
export function newKeyText(): string {
  return toHex(crypto.getRandomValues(new Uint8Array(KEY_BYTES)));
}

const ANONYMIZED_ID = /^[0-9A-Fa-f]{32}$/;
// How many rows to look at: enough to tell, quick on a big file.
const SAMPLE_ROWS = 50;

/**
 * Whether a CSV already looks anonymized: a Student_GUID column whose first rows are mostly 32-character hashes.
 * Anonymizing such a file again would hash the hashes, and its rows would no longer match the college's students.
 * Mostly, not all: a stray malformed ID is left for the server's check to flag, not a reason to hash the rest.
 */
export function looksAnonymized(csvText: string): boolean {
  const [header, ...rows] = parseCsv(csvText.split(/\r?\n/, SAMPLE_ROWS + 1).join("\n"));
  const index = header?.indexOf(ANONYMIZED_COLUMN) ?? -1;
  if (index < 0) return false;
  const values = rows.map((row) => row[index]?.trim() ?? "").filter(Boolean);
  return values.filter((value) => ANONYMIZED_ID.test(value)).length > values.length / 2;
}

/** The header of a CSV, to choose the ID column from. Empty for an empty file. */
export function readHeader(csvText: string): string[] {
  return parseCsv(csvText.split(/\r?\n/, 1)[0] ?? "")[0] ?? [];
}

type AnonymizedCsv = { csvText: string; rowCount: number; blankCount: number };

/** The CSV with `column`'s IDs anonymized and the column renamed Student_GUID. Every other value stays. */
export async function anonymizeCsv(csvText: string, column: string, keyText: string): Promise<AnonymizedCsv> {
  const [header, ...rows] = parseCsv(csvText);
  const index = header?.indexOf(column) ?? -1;
  if (!header || index < 0) throw new Error(`The file has no column ${column}.`);
  const key = await importKey(keyText);
  // One hash per distinct ID: a student on many rows is hashed once.
  const anonymized = new Map<string, string>();
  let blankCount = 0;
  for (const row of rows) {
    const studentId = row[index]?.trim() ?? "";
    if (!studentId) {
      blankCount++;
      continue;
    }
    if (!anonymized.has(studentId)) anonymized.set(studentId, await anonymizeId(key, studentId));
    row[index] = anonymized.get(studentId)!;
  }
  const renamed = header.map((name, position) => (position === index ? ANONYMIZED_COLUMN : name));
  return { csvText: formatCsv([renamed, ...rows]), rowCount: rows.length, blankCount };
}
