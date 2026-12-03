"use client";

import { useState } from "react";

import { describeError } from "@/lib/errors";
import { createInsight, type InsightDefinition, type SavableInsight } from "@/services/insight-library";

export type DraftSaving =
  { status: "idle" | "saving" } | { status: "saved"; id: string } | { status: "error"; message: string };

/** Saving a ready-made Student Insight as a draft (POST /insights), with how it went. */
export function useSaveDraft() {
  const [saving, setSaving] = useState<DraftSaving>({ status: "idle" });

  async function save(draft: SavableInsight, definition: InsightDefinition) {
    setSaving({ status: "saving" });
    try {
      const saved = await createInsight(draft.category_id, definition, draft.source);
      setSaving({ status: "saved", id: saved.id });
    } catch (error) {
      setSaving({ status: "error", message: describeError(error) });
    }
  }

  return { saving, save };
}
