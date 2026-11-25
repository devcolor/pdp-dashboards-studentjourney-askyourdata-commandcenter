"use client";

import { Construction } from "lucide-react";

import { EmptyState } from "@/components/empty-state";
import type { SectionTab } from "@/content/sections";

/** Stands in for a tab until its feature is built: what will go here. */
export function SectionTabPlaceholder({
  tab,
}: {
  /** Only its words: a tab's icon is a component, which can't be handed to a client component. */
  tab: Pick<SectionTab, "label" | "description">;
}) {
  return <EmptyState icon={Construction} title={`${tab.label}: future`} description={tab.description} />;
}
