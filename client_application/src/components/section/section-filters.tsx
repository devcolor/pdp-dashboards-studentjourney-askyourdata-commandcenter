"use client";

import { useState } from "react";
import { SlidersHorizontal, X } from "lucide-react";

import { LabeledSelect } from "@/components/labeled-select";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { getSectionById, type Section, type SectionFilter, type SectionId } from "@/content/sections";
import { useFilterDraft } from "@/hooks/use-filter-draft";
import { useFilterOptions } from "@/hooks/use-filter-options";
import { useFitToViewport } from "@/hooks/use-fit-to-viewport";
import { useSectionFilters } from "@/hooks/use-section-filters";
import { buildFilterSelectItems, type FilterValues } from "@/lib/filters";
import { cn } from "@/lib/utils";

/** The filters column beside a section's content, as in the briefs' dashboards. Shown when there's room. */
export function SectionFilterPanel({ sectionId }: { sectionId: SectionId }) {
  const { elementRef, maxHeight } = useFitToViewport<HTMLElement>();
  return (
    // Always fits in the window; a long filter list scrolls inside it, under Apply.
    <aside
      ref={elementRef}
      aria-label="Filters"
      style={{ maxHeight }}
      className="overflow-y-auto overscroll-contain rounded-2xl border bg-card p-4"
    >
      <SectionFilterForm sectionId={sectionId} />
    </aside>
  );
}

/**
 * When there isn't room for the column: one "Filters" button opening the same form in a sheet, with the
 * applied filters as chips beside it so they stay visible.
 */
export function SectionFilterSheet({ sectionId }: { sectionId: SectionId }) {
  const section = getSectionById(sectionId);
  const { activeFilters, removeFilter } = useSectionFilters(section);
  const [isSheetOpen, setSheetOpen] = useState(false);

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Sheet open={isSheetOpen} onOpenChange={setSheetOpen}>
        <SheetTrigger render={<Button variant="outline" />}>
          <SlidersHorizontal />
          Filters{activeFilters.length > 0 && ` (${activeFilters.length})`}
        </SheetTrigger>
        <SheetContent side="bottom" showCloseButton={false} className="max-h-[85svh] overflow-y-auto rounded-t-2xl">
          <SheetHeader className="sr-only">
            <SheetTitle>Filters</SheetTitle>
            <SheetDescription>They apply to every tab in this section.</SheetDescription>
          </SheetHeader>
          <div className="p-4 pb-8">
            <SectionFilterForm sectionId={sectionId} onApplied={() => setSheetOpen(false)} />
          </div>
        </SheetContent>
      </Sheet>
      {activeFilters.map(({ filter, option }) => (
        <button
          key={filter.key}
          type="button"
          onClick={() => removeFilter(filter.key)}
          className="flex items-center gap-1.5 rounded-full border py-1 pr-2 pl-3 text-xs transition-colors hover:bg-muted"
          aria-label={`Remove filter ${filter.label}: ${option.label}`}
        >
          {option.label}
          <X className="size-3" aria-hidden />
        </button>
      ))}
    </div>
  );
}

/** The form, started fresh from the applied filters whenever they change (Apply, Reset, a chip, Back). */
function SectionFilterForm({ sectionId, onApplied }: { sectionId: SectionId; onApplied?: () => void }) {
  const section = getSectionById(sectionId);
  const { appliedFilterValues, appliedFilterQuery, college } = useSectionFilters(section);
  return (
    <FilterDraftForm
      key={appliedFilterQuery}
      section={section}
      college={college ?? undefined}
      appliedFilterValues={appliedFilterValues}
      onApplied={onApplied}
    />
  );
}

/** "Filters" with Reset and Apply at the top, then one select per filter. Choices are a draft until Apply. */
function FilterDraftForm({
  section,
  college,
  appliedFilterValues,
  onApplied,
}: {
  section: Section;
  /** The college chosen in the college selector, for a section that reads it. */
  college?: string;
  appliedFilterValues: FilterValues;
  onApplied?: () => void;
}) {
  const { filters } = section;
  const { draftFilterValues, setDraftFilterValue, canApply, canReset, applyDraft, clearFilters } = useFilterDraft(
    section,
    appliedFilterValues,
    onApplied,
  );
  // The other filters offer only the values this college has records for.
  const filterOptions = useFilterOptions(college);

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        applyDraft();
      }}
    >
      <div
        className={cn(
          "flex items-center gap-1",
          "sticky top-0 z-10 -mx-4 -mt-4 mb-1 border-b bg-card/95 px-4 py-3 backdrop-blur-sm",
        )}
      >
        <h2 className="mr-auto text-sm font-semibold">Filters</h2>
        {canReset && (
          <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
            Reset
          </Button>
        )}
        <Button type="submit" size="sm" disabled={!canApply}>
          Apply
        </Button>
      </div>
      <div className="flex flex-col gap-4 pt-2 pb-1">
        {filters.map((filter) => (
          <FilterSelectField
            key={filter.key}
            filter={filter}
            value={draftFilterValues[filter.key]}
            availableValues={filterOptions?.[filter.key]}
            onValueChange={(value) => setDraftFilterValue(filter.key, value)}
          />
        ))}
      </div>
    </form>
  );
}

function FilterSelectField({
  filter,
  value,
  availableValues,
  onValueChange,
}: {
  filter: SectionFilter;
  value: string;
  availableValues?: string[];
  onValueChange: (value: string) => void;
}) {
  return (
    <LabeledSelect
      label={filter.label}
      items={buildFilterSelectItems(filter, value, availableValues)}
      value={value}
      onValueChange={onValueChange}
    />
  );
}
