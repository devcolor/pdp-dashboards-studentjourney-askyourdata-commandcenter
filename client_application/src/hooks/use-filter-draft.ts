"use client";

import { useState } from "react";

import type { Section } from "@/content/sections";
import { useSectionFilters } from "@/hooks/use-section-filters";
import { type FilterValues, haveFilterValuesChanged, hasAnyChangedValue } from "@/lib/filters";

/**
 * Filter choices held as a draft until they're applied, so several can change at once. Start it from the
 * applied values; give its component a `key` of the applied query so a new draft starts when they change.
 */
export function useFilterDraft(section: Section, appliedFilterValues: FilterValues, onApplied?: () => void) {
  const { filters } = section;
  const { applyFilterValues, clearFilters, activeFilters } = useSectionFilters(section);
  const [draftFilterValues, setDraftFilterValues] = useState(appliedFilterValues);

  return {
    draftFilterValues,
    setDraftFilterValue: (key: string, value: string) => setDraftFilterValues((draft) => ({ ...draft, [key]: value })),
    canApply: haveFilterValuesChanged(draftFilterValues, appliedFilterValues),
    canReset: activeFilters.length > 0 || hasAnyChangedValue(filters, draftFilterValues),
    applyDraft: () => {
      applyFilterValues(draftFilterValues);
      onApplied?.();
    },
    clearFilters,
  };
}
