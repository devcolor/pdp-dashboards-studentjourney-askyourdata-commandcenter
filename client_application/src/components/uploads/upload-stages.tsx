import { CircleCheck, CircleDashed, CircleMinus, CircleX } from "lucide-react";

import { FlowConnector } from "@/components/flow-connector";
import { PulseDot } from "@/components/pulse-dot";
import type { UploadRun } from "@/hooks/use-college-upload";
import { cn } from "@/lib/utils";

type StageState = "done" | "failed" | "waiting" | "running" | "skipped";

type Stage = { label: string; detail: string; state: StageState };

/** Each stage's state for this run: waiting before an upload, running during it, then how far the file got. */
function buildStages(run: UploadRun): Stage[] {
  const report = run.status === "done" ? run.report : null;
  const pending: StageState = run.status === "uploading" ? "running" : "waiting";
  const afterCheck: StageState = report ? (report.loaded ? "done" : "skipped") : pending;
  const hasRealIds = report?.errors.some((issue) => issue.rule === "student_id_format") ?? false;
  return [
    {
      label: "Anonymize",
      detail: "Real IDs replaced with the college's key, before the file leaves the college",
      state: report ? (hasRealIds ? "failed" : "done") : pending,
    },
    { label: "Upload", detail: "The anonymized CSV is sent", state: report ? "done" : pending },
    {
      label: "Check",
      detail: "Columns, values, repeats, and IDs matched to the college's students",
      state: report ? (report.passed ? "done" : "failed") : pending,
    },
    { label: "Load", detail: "Its rows replace the college's earlier ones, ready to query", state: afterCheck },
    { label: "Keep", detail: "The file is kept as sent, standing in for S3", state: afterCheck },
  ];
}

/**
 * The upload's stages, joined by a flowing dot. After an upload a dot travels once into each stage the file
 * reached, and the line past a failure dims. Left to right from lg up; top to bottom on a phone.
 */
export function UploadStages({ run, uploadCount }: { run: UploadRun; uploadCount: number }) {
  const stages = buildStages(run);
  const isFinished = run.status === "done";

  return (
    <ol className="flex flex-col @3xl:flex-row @3xl:items-stretch" aria-label="Upload stages">
      {stages.map((stage, index) => {
        const next = stages[index + 1];
        const reachesNext = next && (next.state === "done" || next.state === "failed");
        return (
          <li key={stage.label} className="flex flex-col @3xl:flex-1 @3xl:flex-row">
            <div
              className={cn(
                "flex flex-1 flex-col gap-1 rounded-xl border border-t-4 border-t-foreground bg-card p-3 transition-colors duration-500 dark:border-t dark:border-t-border",
                stage.state === "running" && "border-foreground/40 ring-2 ring-foreground/10",
                stage.state === "done" && "border-foreground/30",
                stage.state === "skipped" &&
                  "border-t border-dashed border-t-border bg-transparent text-muted-foreground",
                stage.state === "failed" && "border-destructive/50 border-t-destructive bg-destructive/5",
              )}
            >
              <span className="flex items-center gap-1.5 text-sm font-medium">
                <StageIcon state={stage.state} />
                {stage.label}
              </span>
              <span className="text-xs text-muted-foreground">{stage.detail}</span>
            </div>
            {next && (
              <FlowConnector
                direction="responsive"
                // Before the report, dots keep flowing; after it, one travels into each stage it reached.
                trigger={isFinished ? uploadCount : undefined}
                isActive={!isFinished || Boolean(reachesNext)}
                className="@3xl:w-6"
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}

function StageIcon({ state }: { state: StageState }) {
  if (state === "done") return <CircleCheck aria-label="Done" className="size-4" />;
  if (state === "failed") return <CircleX aria-label="Failed" className="size-4 text-destructive" />;
  if (state === "skipped") return <CircleMinus aria-label="Skipped" className="size-4" />;
  if (state === "running") {
    return (
      <span aria-label="Working" className="flex size-4 items-center justify-center">
        <PulseDot state="healthy" />
      </span>
    );
  }
  return <CircleDashed aria-label="Waiting" className="size-4 text-muted-foreground" />;
}
