/**
 * What happens to a college's file, from its own computer to an analyst's query, as How uploads work shows it.
 * Kept to what the code does: server_application/app/services/uploads/, app/models/college_data.py,
 * app/mock_data/analyst_views.py and normalized-data-model/sources/tutoring_participation/source.yaml.
 */
import {
  Database,
  FileCheck2,
  FileSpreadsheet,
  FolderArchive,
  KeyRound,
  ListChecks,
  type LucideIcon,
  ScrollText,
  Send,
  ShieldCheck,
  Table2,
  Users,
} from "lucide-react";

import type { ProcessLane } from "@/components/process/process-lanes";
import { KNOWN_ID, KNOWN_KEY } from "@/lib/anonymize";

/** Where a step runs. The college's computer is the only place a real student ID exists. */
type Place = "College's computer" | "Server" | "Database";
export const COLLEGE_COMPUTER: Place = "College's computer";

export const PROCESS_LANES: ProcessLane[] = [
  {
    key: "ingestion",
    title: "Ingestion",
    summary: "The college prepares and sends the file. Real IDs stop here.",
    steps: [
      {
        icon: FileSpreadsheet,
        title: "Export",
        detail: "The college exports tutoring rows from its own system, with real student IDs.",
        place: COLLEGE_COMPUTER,
      },
      {
        icon: KeyRound,
        title: "Anonymize",
        detail:
          "When you upload, your browser replaces every ID in the student ID column with its hash, using the college's key. Real IDs never leave your computer.",
        place: COLLEGE_COMPUTER,
      },
      {
        icon: Send,
        title: "Send",
        detail: "Only that anonymized copy is sent. The upload log records its fingerprint (SHA-256), not its rows.",
        place: "Server",
      },
    ],
  },
  {
    key: "transformation",
    title: "Transformation",
    summary: "The server checks every row, then fits it to the data model.",
    steps: [
      {
        icon: ListChecks,
        title: "Check columns and values",
        detail:
          "Against source.yaml: required columns, year and term formats, program names, whole numbers, no repeated rows.",
        place: "Server",
      },
      {
        icon: ShieldCheck,
        title: "Check IDs are hashes",
        detail:
          "Any Student_GUID that isn't a 32-character hash fails the file, and the file itself is never kept: only its report.",
        place: "Server",
      },
      {
        icon: Users,
        title: "Match to PDP",
        detail:
          "Each hashed ID is looked for among that college's PDP students. Under half found fails the file; under 95% passes with a warning.",
        place: "Server",
      },
    ],
  },
  {
    key: "persistence",
    title: "Persistence",
    summary: "What's stored, and the only ways it's read.",
    steps: [
      {
        icon: ScrollText,
        title: "data_uploads",
        detail: "One row per upload, passed or not: the file name, fingerprint, row count, report, who and when.",
        place: "Database",
      },
      {
        icon: Database,
        title: "tutoring_participation",
        detail:
          "If it passed, the rows are saved, replacing only that college's, in the same step as the log entry. The dashboards and Analyst Workspace see them right away.",
        place: "Database",
      },
      {
        icon: FolderArchive,
        title: "Archive",
        detail:
          "Keeps the anonymized file as sent, standing in for S3: a passed one replaces the college's last, a failed one is kept beside its report.",
        place: "Server",
      },
      {
        icon: Table2,
        title: "Analyst view",
        detail:
          "Analyst Workspace reads only a view joined to PDP, with no ID column: a random student_key counts and joins students instead. Dashboards blank any group under 10 students.",
        place: "Database",
      },
    ],
  },
];

/** What the process never keeps, said plainly for a college deciding whether to trust it. */
export const NEVER_KEPT = [
  "A real student ID: it's replaced before the file leaves the college.",
  "The college's key: only the college holds it, so nobody else can reverse a hash.",
  "A file with unhashed IDs: it's rejected, and only its report is saved.",
];

/** One row, followed through the process. The hash is computed live from these. */
export const EXAMPLE_ROW = {
  key: KNOWN_KEY,
  studentId: KNOWN_ID,
  academicYear: "2023-24",
  academicTerm: "FALL",
  programName: "Math Lab",
  sessionsAttended: "3",
};

export type TraceStageKey = "export" | "anonymized" | "checked" | "stored" | "analyst";

type TraceStage = {
  key: TraceStageKey;
  title: string;
  /** Where this copy of the row lives. */
  where: string;
  place: Place;
  note: string;
  icon: LucideIcon;
};

export const TRACE_STAGES: TraceStage[] = [
  {
    key: "export",
    title: "As exported",
    where: "tutoring_raw.csv",
    place: COLLEGE_COMPUTER,
    note: "The real ID. This copy never leaves the college.",
    icon: FileSpreadsheet,
  },
  {
    key: "anonymized",
    title: "Anonymized",
    where: "tutoring.csv",
    place: COLLEGE_COMPUTER,
    note: "The ID column is now Student_GUID: the hash, computed in this browser just now.",
    icon: KeyRound,
  },
  {
    key: "checked",
    title: "Checked",
    where: "The upload report",
    place: "Server",
    note: "Every value passes its rule in source.yaml, and the hash is looked for among the college's PDP students.",
    icon: FileCheck2,
  },
  {
    key: "stored",
    title: "Stored",
    where: "public.tutoring_participation",
    place: "Database",
    note: "As stored: the hash, never the real ID. Analysts can't read this table.",
    icon: Database,
  },
  {
    key: "analyst",
    title: "What an analyst sees",
    where: "analyst.tutoring_participation",
    place: "Database",
    note: "Joined to PDP for age and gateway outcomes, with no ID column at all: a random student_key counts and joins students instead. The PDP values here are illustrative.",
    icon: Table2,
  },
];
