"use client";

import { useState } from "react";

import { FieldList, type FieldType, ShelfBox } from "@/components/chart-studio/fields";
import { useChartOptions } from "@/hooks/use-chart-options";
import type { ChartStudioState } from "@/hooks/use-chart-studio";
import { findGrouping, findMeasure } from "@/lib/chart-studio";
import { chipClasses } from "@/lib/surfaces";

/**
 * Building a chart from the catalog: the fields beside, then what it should show and its three boxes. Chart Studio
 * and the Student Insight Builder share it; what goes under the boxes (the chart, or nothing) is theirs.
 */
export function ChartBuilder({ studio, children }: { studio: ChartStudioState; children?: React.ReactNode }) {
  const options = useChartOptions();
  const { spec } = studio;
  const [dragging, setDragging] = useState<FieldType | null>(null);
  const chosen = options.intents.find((intent) => intent.id === spec.intent);
  const label = (find: typeof findGrouping, id: string | null) =>
    id ? [{ id, label: find(options, id)?.label ?? id }] : [];

  return (
    <div className="flex flex-col gap-6 @3xl:flex-row @3xl:items-start">
      <aside aria-label="Fields" className="rounded-2xl border p-4 @3xl:sticky @3xl:top-4 @3xl:w-64 @3xl:shrink-0">
        <FieldList onPlace={studio.place} onDragging={setDragging} />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col gap-5">
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-semibold">What should this chart show?</legend>
          <div className="flex flex-wrap gap-2">
            {options.intents.map((intent) => (
              <button
                key={intent.id}
                type="button"
                aria-pressed={spec.intent === intent.id}
                title={`Like “${intent.example}”`}
                onClick={() => studio.setIntent(intent.id)}
                className={chipClasses(spec.intent === intent.id)}
              >
                {intent.label}
              </button>
            ))}
          </div>
          {/* The example question only for the choice made, so the row stays short. */}
          {chosen && <p className="text-xs text-muted-foreground">Like &ldquo;{chosen.example}&rdquo;</p>}
        </fieldset>
        <div className="grid gap-3 @xl:grid-cols-3">
          <ShelfBox
            shelf="measures"
            step={1}
            label="Measures"
            hint="a measure"
            accepts="measure"
            items={spec.measures.map((id) => ({ id, label: findMeasure(options, id)?.label ?? id }))}
            capacity={spec.splitBy ? 1 : options.max_series}
            dragging={dragging}
            onPlace={studio.place}
            onRemove={(id) => studio.remove("measures", id)}
          />
          <ShelfBox
            shelf="across"
            step={2}
            label="Across the chart"
            hint="a group"
            accepts="grouping"
            items={label(findGrouping, spec.across)}
            capacity={1}
            dragging={dragging}
            onPlace={studio.place}
            onRemove={() => studio.remove("across")}
          />
          <ShelfBox
            shelf="splitBy"
            step={3}
            label="Split by (optional)"
            hint="a group to compare"
            accepts="grouping"
            items={label(findGrouping, spec.splitBy)}
            capacity={1}
            dragging={dragging}
            onPlace={studio.place}
            onRemove={() => studio.remove("splitBy")}
          />
        </div>
        {studio.notice && (
          <p className="text-sm" role="status">
            {studio.notice}
          </p>
        )}
        {children}
      </div>
    </div>
  );
}
