"use client";

import { PencilLine } from "lucide-react";
import Link from "next/link";

import { CopyButton } from "@/components/copy-button";
import { DuplicateNotice } from "@/components/insight-builder/duplicate-notice";
import { Notice } from "@/components/notice";
import { Panel } from "@/components/panel";
import { Pill } from "@/components/pill";
import { Button, buttonVariants } from "@/components/ui/button";
import { useChartOptions } from "@/hooks/use-chart-options";
import { useAccess } from "@/hooks/use-me";
import type { DraftSaving } from "@/hooks/use-save-draft";
import { meets } from "@/lib/access";
import { describeRecipe } from "@/lib/askme-analyst";
import { editDraftHref, type InsightRef, openInsightHref } from "@/lib/insight-builder";
import type { InsightDefinition, SavableInsight } from "@/services/insight-library";

type DraftProps = { draft: SavableInsight; definition: InsightDefinition; saving: DraftSaving; onSave: () => void };

/** `sameQueryAs`: the published insight that already runs its query, so it couldn't be published. */
type InsightDraftCardProps = DraftProps & { sameQueryAs: InsightRef | null };

/**
 * A Student Insight ready to save (from Askme Analyst or Askme What-If): its words, its recipe, and its bullets as
 * written, with their placeholders. It saves as a draft; the Student Insight Builder edits it before saving, or
 * publishes it once saved.
 */
export function InsightDraftCard({ draft, definition, sameQueryAs, saving, onSave }: InsightDraftCardProps) {
  const options = useChartOptions();

  return (
    <Panel aria-labelledby="insight-draft-heading">
      <header className="flex items-center justify-between gap-3">
        <h2 id="insight-draft-heading" className="font-semibold tracking-tight">
          Student Insight draft
        </h2>
        <Pill>{saving.status === "saved" ? "Saved as a draft" : "Not saved"}</Pill>
      </header>
      <dl className="flex flex-col gap-3 text-sm">
        <DraftField label="Category">{draft.category}</DraftField>
        <DraftField label="Question">{definition.question}</DraftField>
        <DraftField label="Title">{definition.title}</DraftField>
        <DraftField label="Chart">{describeRecipe(definition, options)}</DraftField>
        <DraftField label="Keywords">
          <span className="flex flex-wrap gap-1.5">
            {definition.keywords.map((keyword) => (
              <Pill key={keyword}>{keyword}</Pill>
            ))}
          </span>
        </DraftField>
        <DraftField label="Bullets as written">
          <ul className="flex flex-col gap-1.5">
            {definition.bullets.map((template) => (
              <li key={template} className="rounded-lg bg-muted px-3 py-2 font-mono text-xs">
                {template}
              </li>
            ))}
          </ul>
        </DraftField>
      </dl>
      {sameQueryAs && <DuplicateNotice of={sameQueryAs} />}
      <DraftActions draft={draft} definition={definition} saving={saving} onSave={onSave} />
      <CopyButton text={JSON.stringify({ ...draft, definition }, null, 2)} label="Copy template" />
    </Panel>
  );
}

/**
 * Save it as a draft, or change it in the Student Insight Builder first; once saved, where to publish it. Anyone can see
 * the draft, but only roles that write insights can save one: the others can copy the template for an analyst.
 */
function DraftActions({ draft, definition, saving, onSave }: DraftProps) {
  const access = useAccess();
  if (!meets("insights.edit", access ?? null))
    return (
      <p className="text-xs text-muted-foreground">
        Saving it as a Student Insight needs a role that writes insights. Copy the template below to share it with an
        analyst.
      </p>
    );
  if (saving.status === "saved")
    return (
      <Notice>
        Saved as a draft.{" "}
        <Link href={openInsightHref(saving.id)} className="font-medium underline underline-offset-4">
          Open it in the Student Insight Builder
        </Link>{" "}
        to publish it, so Askme answers it for every college.
      </Notice>
    );
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Button type="button" size="sm" onClick={onSave} disabled={saving.status === "saving"}>
          {saving.status === "saving" ? "Saving…" : "Save as draft"}
        </Button>
        <Link
          href={editDraftHref(draft.category_id, definition)}
          className={buttonVariants({ variant: "outline", size: "sm" })}
        >
          <PencilLine aria-hidden />
          Edit in Insight Builder
        </Link>
      </div>
      {saving.status === "error" && (
        <p role="alert" className="text-sm text-destructive">
          It couldn&apos;t be saved: {saving.message}
        </p>
      )}
    </div>
  );
}

function DraftField({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
