"use client";

import { Eye } from "lucide-react";
import { useState } from "react";

import { PreviewAnswer, PreviewStatus } from "@/components/insight-builder/insight-preview";
import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { Notice } from "@/components/notice";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useScopeCollege } from "@/hooks/use-college";
import { useInsightPreview } from "@/hooks/use-insight-preview";
import { getCollege } from "@/content/colleges";
import type { InsightRecord, InsightStatus } from "@/services/insight-library";

const whereItShows: Record<InsightStatus, (category: string) => string> = {
  published: (category) => `Published: Askme › Top Student Insights lists it under ${category}, for every college.`,
  draft: (category) =>
    `Draft: only the Student Insight Builder shows it. Once published, Askme › Top Student Insights lists it under ${category}.`,
  retired: () => "Retired: Askme no longer answers it. Edit › Back to drafts brings it back.",
};

/**
 * A row's Preview: the insight as people see it in Askme, for the chosen college, from the latest data, without
 * opening the editor. Works for drafts and retired insights too, which nobody else sees.
 */
export function PreviewButton({ record, category }: { record: InsightRecord; category: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button type="button" variant="ghost" size="sm" className="shrink-0" onClick={() => setOpen(true)}>
        <Eye aria-hidden />
        Preview
      </Button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="right" className="@container w-full overflow-y-auto data-[side=right]:sm:max-w-3xl">
          <SheetHeader>
            <SheetTitle>Preview: how people see it</SheetTitle>
            <SheetDescription>{whereItShows[record.status](category)}</SheetDescription>
          </SheetHeader>
          {/* Only rendered while open, so the server is asked only when someone looks. */}
          {open && <PreviewBody record={record} category={category} />}
        </SheetContent>
      </Sheet>
    </>
  );
}

function PreviewBody({ record, category }: { record: InsightRecord; category: string }) {
  const college = useScopeCollege();
  const { resource, retry, isSettling } = useInsightPreview(record.definition, college);
  const { question, title } = record.definition;

  return (
    <div className="flex flex-col gap-6 px-4 pb-6">
      {record.needs_attention && <Notice role="note">Needs attention: {record.needs_attention}</Notice>}
      <PreviewPart label="In the Student Insights list">
        <h3 className="text-sm font-semibold">{category}</h3>
        <div className="flex flex-col gap-0.5 rounded-2xl border px-4 py-3 text-sm">
          <span className="font-medium">{question}</span>
          <span className="text-muted-foreground">{title}</span>
        </div>
      </PreviewPart>
      <PreviewPart label="When someone opens it">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <ChosenCollegeNote lead="Previewing for" collegeName={getCollege(college).name} />
          <PreviewStatus resource={resource} isSettling={isSettling} />
        </div>
        <PreviewAnswer resource={resource} retry={retry} waitingFor={null} />
      </PreviewPart>
    </div>
  );
}

/** One part of the preview, with a small label saying where people see it. */
function PreviewPart({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section aria-label={label} className="flex flex-col gap-3">
      <p className="text-xs font-medium text-muted-foreground">{label}</p>
      {children}
    </section>
  );
}
