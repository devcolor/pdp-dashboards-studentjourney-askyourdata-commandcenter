/**
 * PDP's official definitions (National Student Clearinghouse), read from their JSON source in data/dictionaries/:
 * one file each for Cohort, Course and Financial Aid, one entry per field, with the columns of our data it covers.
 * Server only: it reads the repo's files, which is fine for the sandbox (development only).
 *
 * Next: load the same JSON on the server and serve it through the API, so Chart Studio, the SQL Playground and
 * Askme read the same definitions.
 */

import { readFile } from "node:fs/promises";
import path from "node:path";

export type PdpFile = "cohort" | "course" | "financial_aid";

/** A block of a definition: a paragraph, or a list (allowed values, what's included). */
export type DefinitionBlock = { type: "text"; text: string } | { type: "list"; items: string[] };

/** One file's dictionary, as the page needs it. */
export type PdpFileInfo = { id: PdpFile; label: string; about: string; source: string };

export type PdpField = {
  /** Unique across the files: file plus name. */
  id: string;
  file: PdpFile;
  name: string;
  blocks: DefinitionBlock[];
  /** Our data's columns this definition covers. */
  columns: string[];
  /** Fields that identify a student. Colleges remove or hash them before uploading, so they're never in our data. */
  identifiesStudent: boolean;
  /** Set when PDP's text doesn't define it and our notes do, like a column only our synthetic data has. */
  fromOurNotes: boolean;
};

/** The JSON's shape (data/dictionaries/pdp_*_dictionary.json). */
type DictionaryJson = {
  id: PdpFile;
  title: string;
  about: string;
  fields: {
    name: string;
    definition: DefinitionBlock[];
    columns: { name: string; note?: string }[];
    identifies_student: boolean;
    source?: "column_lookup" | "our_data";
  }[];
};

const FILES: { id: PdpFile; label: string; json: string }[] = [
  { id: "cohort", label: "Cohort", json: "pdp_cohort_dictionary.json" },
  { id: "course", label: "Course", json: "pdp_course_dictionary.json" },
  { id: "financial_aid", label: "Financial Aid", json: "pdp_financial_aid_dictionary.json" },
];

const DICTIONARY_DIR = path.join(process.cwd(), "..", "data", "dictionaries");

/** Read on every request, so an edit to the JSON shows on the next reload. Call it inside a Suspense boundary. */
export async function loadPdpDictionary(): Promise<{ files: PdpFileInfo[]; fields: PdpField[] }> {
  const dictionaries = await Promise.all(
    FILES.map(async (file) => ({
      file,
      json: JSON.parse(await readFile(path.join(DICTIONARY_DIR, file.json), "utf8")) as DictionaryJson,
    })),
  );
  return {
    files: dictionaries.map(({ file, json }) => ({
      id: file.id,
      label: file.label,
      about: json.about,
      source: file.json,
    })),
    fields: dictionaries.flatMap(({ file, json }) =>
      json.fields.map((field) => ({
        id: `${file.id}:${field.name}`,
        file: file.id,
        name: field.name,
        blocks: field.definition,
        columns: field.columns.map((column) => column.name),
        identifiesStudent: field.identifies_student,
        fromOurNotes: Boolean(field.source),
      })),
    ),
  };
}
