"use client";

import { Check } from "lucide-react";
import { useEffect, useState } from "react";

import { Pager } from "@/components/pager";
import { PlacePill } from "@/components/process/process-lanes";
import { COLLEGE_COMPUTER, EXAMPLE_ROW, TRACE_STAGES, type TraceStageKey } from "@/content/upload-process";
import { anonymizeId, importKey, KNOWN_ANSWER } from "@/lib/anonymize";
import { cn } from "@/lib/utils";

/** The example row's hash, computed in this browser with the upload form's own code. */
function useExampleHash(): string | null {
  const [hash, setHash] = useState<string | null>(null);
  useEffect(() => {
    let current = true;
    importKey(EXAMPLE_ROW.key)
      .then((key) => anonymizeId(key, EXAMPLE_ROW.studentId))
      .then((value) => current && setHash(value))
      .catch(() => current && setHash(null));
    return () => {
      current = false;
    };
  }, []);
  return hash;
}

type Cell = { column: string; value: string; highlight?: boolean };

// When and by whom the example was uploaded: the name is the one Data Uploads asks for.
const UPLOADED_AT = "2026-11-10 14:30";
const UPLOADED_BY = "A. Analyst";

/**
 * The row's columns at each stage, as the server names them: the file's (source.yaml), the stored table's
 * (app/models/college_data.py) and the analyst view's (app/mock_data/analyst_views.py).
 */
function traceCells(stage: TraceStageKey, hash: string): Cell[] {
  const { studentId, academicYear, academicTerm, programName, sessionsAttended } = EXAMPLE_ROW;
  const rest: Cell[] = [
    { column: "academic_year", value: academicYear },
    { column: "academic_term", value: academicTerm },
    { column: "program_name", value: programName },
    { column: "sessions_attended", value: sessionsAttended },
  ];
  switch (stage) {
    case "export":
      return [{ column: "Student_ID", value: studentId, highlight: true }, ...rest];
    case "anonymized":
    case "checked":
      return [{ column: "Student_GUID", value: hash, highlight: true }, ...rest];
    case "stored":
      return [
        // Example College B's institution_id (app/mock_data/cohort_records.py INSTITUTION_IDS).
        { column: "institution_id", value: "2" },
        { column: "student_id", value: hash, highlight: true },
        ...rest,
        { column: "upload_id", value: "→ data_uploads" },
        { column: "uploaded_at", value: UPLOADED_AT },
        { column: "uploaded_by", value: UPLOADED_BY },
      ];
    case "analyst":
      return [
        { column: "organization", value: "EXAMPLE_B" },
        // A random stand-in for the student, from public.student_keys: it counts and joins students, never names one.
        { column: "student_key", value: "3f9c1a7e52b04d68", highlight: true },
        { column: "institution_id", value: "2" },
        { column: "student_age", value: "20 and younger" },
        { column: "cohort", value: academicYear },
        { column: "gateway_math_status", value: "R" },
        { column: "completed_gateway_math_year1", value: "C" },
        { column: "gateway_english_status", value: "R" },
        { column: "completed_gateway_english_year1", value: "D" },
        ...rest,
        { column: "uploaded_at", value: UPLOADED_AT },
        { column: "uploaded_by", value: UPLOADED_BY },
        { column: "in_year_1", value: "true" },
        { column: "matched_to_pdp", value: "true" },
      ];
  }
}

/** One row, a stage at a time: how it looks and where it lives at each step. */
export function UploadRowTrace() {
  const hash = useExampleHash();
  const [index, setIndex] = useState(0);
  const stage = TRACE_STAGES[index];
  const cells = traceCells(stage.key, hash ?? "…");

  return (
    <div className="flex flex-col gap-4">
      <ol className="flex flex-wrap gap-2" aria-label="Stages of the example row">
        {TRACE_STAGES.map((item, itemIndex) => (
          <li key={item.key}>
            <button
              type="button"
              onClick={() => setIndex(itemIndex)}
              aria-current={itemIndex === index ? "step" : undefined}
              className={cn(
                "flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs transition-colors",
                itemIndex === index ? "bg-foreground text-background" : "text-muted-foreground hover:bg-muted",
              )}
            >
              <item.icon aria-hidden className="size-3.5" />
              {itemIndex + 1}. {item.title}
            </button>
          </li>
        ))}
      </ol>

      <div className="flex flex-col gap-3 rounded-2xl border bg-card p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="mr-auto font-mono text-sm font-semibold">{stage.where}</h3>
          <PlacePill place={stage.place} highlight={stage.place === COLLEGE_COMPUTER} />
        </div>
        <p className="text-sm text-muted-foreground">{stage.note}</p>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr>
                {cells.map((cell) => (
                  <th key={cell.column} className="border-b px-2 py-1.5 font-mono font-medium whitespace-nowrap">
                    {cell.column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                {cells.map((cell) => (
                  <td
                    key={cell.column}
                    className={cn(
                      "px-2 py-1.5 font-mono whitespace-nowrap",
                      cell.highlight && "bg-muted font-semibold",
                    )}
                  >
                    {cell.value}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
        {stage.key === "anonymized" && hash && (
          <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
            <Check aria-hidden className="mt-px size-3.5 shrink-0" />
            {hash === KNOWN_ANSWER
              ? `Key "${EXAMPLE_ROW.key}" and ID ${EXAMPLE_ROW.studentId} give the same hash as the college's script.`
              : "This browser's hash differs from the script's known answer."}
          </p>
        )}
        {stage.key === "analyst" && (
          <p className="text-xs text-muted-foreground">
            No student_id or Student_GUID column: an analyst can count and compare, but not point to a student.
          </p>
        )}
      </div>

      <Pager
        noun="Step"
        page={index + 1}
        pageCount={TRACE_STAGES.length}
        onPageChange={(step) => setIndex(step - 1)}
        className="justify-center"
      />
    </div>
  );
}
