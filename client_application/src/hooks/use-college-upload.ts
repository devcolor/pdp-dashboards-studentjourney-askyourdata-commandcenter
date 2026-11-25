"use client";

import { useCallback, useState } from "react";

import { getCollege, toUploadCode } from "@/content/colleges";
import { useApiResource } from "@/hooks/use-api-resource";
import { useCollege } from "@/hooks/use-college";
import { ANONYMIZED_COLUMN, anonymizeCsv, looksAnonymized, readHeader } from "@/lib/anonymize";
import { ensureCollegeKey } from "@/lib/college-keys";
import { describeError } from "@/lib/errors";
import { readUploaderName, saveUploaderName } from "@/lib/uploader-name";
import { datasetsFor, formatBytes, LOG_FIRST, nextLogLimit, type UploadReport } from "@/lib/uploads";
import { fetchUploadLog, fetchUploadOptions, uploadCollegeFile } from "@/services/uploads";

/** The ID column to suggest: Student_GUID, else the first with "id" in its name, else the first. */
function guessIdColumn(header: string[]): string | null {
  return (
    header.find((name) => name === ANONYMIZED_COLUMN) ?? header.find((name) => /id/i.test(name)) ?? header[0] ?? null
  );
}

export type UploadRun =
  | { status: "idle" }
  | { status: "uploading" }
  | { status: "done"; report: UploadReport }
  | { status: "error"; message: string };

/**
 * An upload: the dataset and file chosen for the college chosen in the college selector, sending it, and the
 * report that comes back. Also the upload log, read again after each upload.
 */
export function useCollegeUpload() {
  const { resource: options, retry: retryOptions } = useApiResource(fetchUploadOptions);
  // The one college chosen for the whole app, as uploads spell it (example_a); none until the browser's choice is read.
  const { college } = useCollege();
  const chosenCollege = college ? toUploadCode(college) : null;
  // How many of the log's entries it shows grows on request. Only the chosen college's uploads; until it's known,
  // wait rather than list every college's.
  const [logLimit, setLogLimit] = useState(LOG_FIRST);
  const loadLog = useCallback(
    () => (chosenCollege ? fetchUploadLog(logLimit, chosenCollege) : new Promise<never>(() => {})),
    [logLimit, chosenCollege],
  );
  const { resource: log, retry: refreshLog } = useApiResource(loadLog);
  const [dataset, setDataset] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [fileProblem, setFileProblem] = useState<string | null>(null);
  const [header, setHeader] = useState<string[]>([]);
  const [idColumn, setIdColumn] = useState<string | null>(null);
  // The chosen file already has hashed Student_GUIDs, so it's sent as is; otherwise its IDs are anonymized here.
  const [fileLooksAnonymized, setFileLooksAnonymized] = useState(false);
  const [run, setRun] = useState<UploadRun>({ status: "idle" });
  // Read once in the browser; the form that shows it renders only after the options load, so never on the server.
  const [uploaderName, setUploaderNameState] = useState<string | null>(() =>
    typeof window === "undefined" ? null : readUploaderName(),
  );
  // Counts uploads, so each report replays the stages' animation.
  const [uploadCount, setUploadCount] = useState(0);

  // A report is about the college it was uploaded for: when the college changes, it goes.
  const [runCollege, setRunCollege] = useState(chosenCollege);
  if (runCollege !== chosenCollege) {
    setRunCollege(chosenCollege);
    setRun({ status: "idle" });
  }

  const loaded = options.status === "success" ? options.data : null;
  // A college sees its own datasets and the ones any college uploads; switching college keeps the dataset if the
  // new college has it too, and otherwise falls back to its first. Until someone chooses, the first in the list.
  const datasets = loaded ? datasetsFor(loaded.datasets, chosenCollege) : [];
  const chosenDataset = datasets.find((option) => option.key === dataset)?.key ?? datasets[0]?.key ?? null;
  const datasetDetails = datasets.find((option) => option.key === chosenDataset) ?? null;
  const needsAnonymizing = Boolean(file) && !fileLooksAnonymized;

  /** Keep a dropped or picked file if it's a CSV under the size limit; otherwise say why not. */
  function chooseFile(next: File | null) {
    setRun({ status: "idle" });
    setHeader([]);
    setIdColumn(null);
    setFileLooksAnonymized(false);
    if (next === null) {
      setFile(null);
      setFileProblem(null);
      return;
    }
    if (!next.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setFileProblem(`${next.name} isn't a .csv file.`);
      return;
    }
    if (loaded && next.size > loaded.max_bytes) {
      setFile(null);
      setFileProblem(`${next.name} is ${formatBytes(next.size)}; the limit is ${formatBytes(loaded.max_bytes)}.`);
      return;
    }
    setFile(next);
    setFileProblem(null);
    // Read here, in the browser, to offer the file's columns as the ID column.
    void next.text().then((text) => {
      const columns = readHeader(text);
      setHeader(columns);
      setIdColumn(guessIdColumn(columns));
      setFileLooksAnonymized(looksAnonymized(text));
    });
  }

  /** The file to send: as chosen, or with its real IDs anonymized here first. */
  async function fileToSend(chosen: File): Promise<File> {
    if (!needsAnonymizing) return chosen;
    if (!chosenCollege || !idColumn) throw new Error("Choose the column with the real IDs.");
    // The college's key, made and kept in this browser the first time; nothing is downloaded or sent.
    const key = ensureCollegeKey(chosenCollege);
    const { csvText } = await anonymizeCsv(await chosen.text(), idColumn, key);
    return new File([csvText], chosen.name, { type: "text/csv" });
  }

  /** Who's uploading: asked in a dialog before the first upload, then remembered by this browser. */
  function setUploaderName(name: string) {
    saveUploaderName(name);
    setUploaderNameState(name);
  }

  /** Upload as `name` when given (just entered in the dialog), else as the name remembered. */
  async function upload(name: string | null = uploaderName) {
    if (!file || !chosenCollege || !chosenDataset || !name || run.status === "uploading") return;
    setRun({ status: "uploading" });
    setUploadCount((count) => count + 1);
    try {
      const sent = await fileToSend(file);
      setRun({ status: "done", report: await uploadCollegeFile(chosenCollege, chosenDataset, sent, name) });
    } catch (error) {
      setRun({ status: "error", message: describeError(error) });
    }
    refreshLog();
  }

  return {
    options,
    retryOptions,
    log,
    refreshLog,
    logLimit,
    /** Show more of the history: 5 opens to 20, then 20 more at a time. */
    showMoreLog: () => setLogLimit(nextLogLimit),
    /** The chosen college as uploads spell it (example_a), or null until it's known. */
    college: chosenCollege,
    /** Its name, e.g. Example College A, for "Uploading for Example College A". */
    collegeName: college ? getCollege(college).name : null,
    /** The datasets the chosen college can upload. */
    datasets,
    dataset: chosenDataset,
    setDataset: (next: string) => {
      setDataset(next);
      setRun({ status: "idle" });
    },
    datasetDetails,
    file,
    fileProblem,
    chooseFile,
    run,
    uploadCount,
    upload,
    /** Who's uploading, or null until they've said. */
    uploaderName,
    setUploaderName,
    /** The file has real student IDs, so they're anonymized here before it's sent. */
    needsAnonymizing,
    header,
    idColumn,
    setIdColumn,
    canUpload:
      Boolean(file && chosenCollege && chosenDataset) &&
      (!needsAnonymizing || Boolean(idColumn)) &&
      run.status !== "uploading",
  };
}

/** Everything the Data Uploads page reads and does. */
export type CollegeUploadState = ReturnType<typeof useCollegeUpload>;
