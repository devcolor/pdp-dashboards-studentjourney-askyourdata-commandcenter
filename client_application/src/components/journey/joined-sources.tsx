import { DatabaseZap, FileUp, Link2 } from "lucide-react";

import { FlowConnector } from "@/components/flow-connector";

/**
 * What makes Student Journey different: it joins PDP to the college's own files, student by student, through the
 * anonymized student ID, so neither side ever holds a name.
 */
export function JoinedSources() {
  return (
    <section aria-label="What this page joins" className="rounded-2xl border bg-muted/30 p-4 @3xl:p-5">
      <div className="flex flex-col items-stretch @3xl:flex-row @3xl:items-center">
        <Source icon={DatabaseZap} title="PDP AR files" detail="Cohort and course records" />
        <div className="flex flex-col items-center @3xl:flex-1 @3xl:flex-row">
          <FlowConnector direction="responsive" className="@3xl:flex-1" />
          <span className="flex items-center gap-1.5 rounded-full border bg-background px-3 py-1 text-xs whitespace-nowrap text-muted-foreground">
            <Link2 aria-hidden className="size-3.5" />
            joined by anonymized student ID
          </span>
          <FlowConnector direction="responsive" className="@3xl:flex-1" />
        </div>
        <Source icon={FileUp} title="The college's own data" detail="Uploaded by the college" />
      </div>
    </section>
  );
}

function Source({ icon: Icon, title, detail }: { icon: typeof DatabaseZap; title: string; detail: string }) {
  return (
    // Its words wrap when the strip is short of room (beside the filters), rather than running past its edge.
    <div className="flex min-w-0 items-center gap-3 rounded-xl border bg-background px-4 py-3">
      <Icon aria-hidden className="size-4 shrink-0" />
      <span className="flex flex-col leading-tight">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{detail}</span>
      </span>
    </div>
  );
}
