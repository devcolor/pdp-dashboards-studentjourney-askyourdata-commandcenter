import { CircleAlert, CircleCheck, CircleX, TriangleAlert } from "lucide-react";
import Link from "next/link";

import { Eyebrow } from "@/components/eyebrow";
import { Pill } from "@/components/pill";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { sectionTabHref } from "@/lib/sections";
import { describeIssueRows, type UploadIssue, type UploadReport } from "@/lib/uploads";
import { cn } from "@/lib/utils";

// SQL Playground is Analyst Workspace's first tool, at the section's own address.
const SQL_PLAYGROUND_HREF = sectionTabHref("analyst-workspace", "sql-playground");

function reportTitle(report: UploadReport): string {
  if (report.passed) return `${report.file_name} passed, and ${report.loaded_rows.toLocaleString()} rows are loaded.`;
  const problems = `${report.errors.length} ${report.errors.length === 1 ? "problem" : "problems"}`;
  return `${report.file_name} didn't pass: ${problems} to fix.`;
}

function whereKept(report: UploadReport): string {
  if (!report.passed) return "Kept, with its report, in ";
  return report.replaced_existing ? "Replaced the college's last file at " : "Filed at ";
}

/** What the server found: the verdict, where the file went, the match rate, and each problem. */
export function UploadReportView({ report }: { report: UploadReport }) {
  return (
    <section aria-labelledby="upload-report-heading" className="flex flex-col gap-4">
      <Alert variant={report.passed ? "default" : "destructive"}>
        {report.passed ? <CircleCheck /> : <CircleX />}
        <AlertTitle id="upload-report-heading">{reportTitle(report)}</AlertTitle>
        <AlertDescription>
          {report.stored_as && (
            <p>
              {whereKept(report)}
              <code className="font-mono text-xs">{report.stored_as}</code>.
            </p>
          )}
          <p>{report.next_step}</p>
          {report.loaded && (
            <Link href={SQL_PLAYGROUND_HREF} className="font-medium underline underline-offset-4">
              Open SQL Playground
            </Link>
          )}
        </AlertDescription>
      </Alert>

      <div className="flex flex-wrap gap-2">
        <Pill>{report.row_count.toLocaleString()} rows</Pill>
        <Pill>{report.columns.length} columns</Pill>
        {report.match && (
          <Pill>
            {report.match.matched.toLocaleString()} of {report.match.student_ids.toLocaleString()} IDs are this
            college&rsquo;s students ({Math.round(report.match.rate * 1000) / 10}%)
          </Pill>
        )}
      </div>

      {report.errors.length > 0 && <IssueList title="Errors" issues={report.errors} tone="error" />}
      {report.warnings.length > 0 && <IssueList title="Warnings" issues={report.warnings} tone="warning" />}
    </section>
  );
}

/** Each problem: what's wrong, where, why it matters, and how to fix it. */
function IssueList({ title, issues, tone }: { title: string; issues: UploadIssue[]; tone: "error" | "warning" }) {
  const Icon = tone === "error" ? CircleAlert : TriangleAlert;
  return (
    <section className="flex flex-col gap-2 rounded-2xl border p-5">
      <Eyebrow>{title}</Eyebrow>
      <ul className="flex flex-col divide-y">
        {issues.map((issue) => {
          const where = [issue.column, describeIssueRows(issue)].filter(Boolean).join(" · ");
          return (
            <li key={`${issue.rule}-${issue.column ?? "file"}`} className="flex gap-3 py-3 text-sm">
              <Icon
                aria-hidden
                className={cn(
                  "mt-0.5 size-4 shrink-0",
                  tone === "error" ? "text-destructive" : "text-muted-foreground",
                )}
              />
              <div className="flex flex-col gap-1">
                <span className="font-medium">{issue.message}</span>
                {where && <span className="font-mono text-xs text-muted-foreground">{where}</span>}
                <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-muted-foreground">
                  <dt className="font-medium text-foreground">Why</dt>
                  <dd>{issue.why}</dd>
                  <dt className="font-medium text-foreground">Fix</dt>
                  <dd>{issue.fix}</dd>
                </dl>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
