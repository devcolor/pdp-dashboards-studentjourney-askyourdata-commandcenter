import { NeverKeptList } from "@/components/process/never-kept-list";
import { ProcessLanes } from "@/components/process/process-lanes";
import { UploadRowTrace } from "@/components/uploads/upload-row-trace";
import { COLLEGE_COMPUTER, NEVER_KEPT, PROCESS_LANES } from "@/content/upload-process";

/**
 * Analyst Workspace › Data Uploads › How uploads work: what happens to a college's file, from its own computer to
 * what analysts read, one row followed through every step, and what's never kept.
 */
export function HowUploadsWork() {
  return (
    <div className="flex flex-col gap-10">
      <section aria-labelledby="upload-process-heading" className="flex flex-col gap-4">
        <TabSectionHeading id="upload-process-heading" title="Ingestion, transformation and persistence">
          Tutoring participation is the example; every dataset works the same way.
        </TabSectionHeading>
        <ProcessLanes lanes={PROCESS_LANES} label="Upload process" highlightPlace={COLLEGE_COMPUTER} />
      </section>

      <section aria-labelledby="upload-trace-heading" className="flex flex-col gap-4">
        <TabSectionHeading id="upload-trace-heading" title="Follow one row">
          One tutoring row at each step: what it looks like, and where it lives.
        </TabSectionHeading>
        <UploadRowTrace />
      </section>

      <NeverKeptList title="Never kept, anywhere in the app" items={NEVER_KEPT} />
    </div>
  );
}

function TabSectionHeading({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <h2 id={id} className="text-lg font-semibold tracking-tight">
        {title}
      </h2>
      <p className="text-sm text-muted-foreground">{children}</p>
    </div>
  );
}
