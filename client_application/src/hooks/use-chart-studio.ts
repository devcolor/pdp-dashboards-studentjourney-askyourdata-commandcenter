"use client";

import { useState } from "react";

import { type ChartSpec, emptySpec } from "@/content/chart-studio";
import { useChartOptions } from "@/hooks/use-chart-options";
import { useScopeCollege } from "@/hooks/use-college";
import { findGrouping as findGroupingIn, findMeasure as findMeasureIn } from "@/lib/chart-studio";
import type { ChartKind, Intent } from "@/services/charts";

/** Where a field can go: the measures, across the chart, or the split. */
export type Shelf = "measures" | "across" | "splitBy";

/**
 * Chart Studio's state: the chart being built, from `initial` (empty unless the Student Insight Builder opens an insight's).
 * The server writes and runs each chart from its spec (services/charts.ts); an insight keeps the spec as its strategy.
 */
export function useChartStudio(initial: ChartSpec = emptySpec) {
  const options = useChartOptions();
  const findMeasure = (id: string) => findMeasureIn(options, id);
  const findGrouping = (id: string | null) => findGroupingIn(options, id);
  const maxSeries = options.max_series;
  const college = useScopeCollege();
  const [built, setSpec] = useState<ChartSpec>(initial);
  // The chart is always for the college chosen in the college selector, whatever college it was opened with.
  const spec: ChartSpec = { ...built, college };
  // A short line about the last change, when it wasn't what was asked: "With a split, a chart shows one measure."
  const [notice, setNotice] = useState<string | null>(null);

  function update(next: ChartSpec, message: string | null = null) {
    setSpec(next);
    setNotice(message);
  }

  function addMeasure(id: string) {
    const measure = findMeasure(id);
    if (!measure || spec.measures.includes(id)) return;
    // Counts and shares don't sit on a rate's scale, so they're charted on their own.
    const mixesScales =
      spec.measures.length > 0 &&
      (measure.kind !== "rate" || spec.measures.some((other) => findMeasure(other)?.kind !== "rate"));
    if (mixesScales) {
      update({ ...spec, measures: [id] }, `${measure.label} is charted on its own, so it replaced the other measures.`);
      return;
    }
    if (spec.splitBy) {
      update({ ...spec, measures: [id] }, "With a split, a chart shows one measure, so this one replaced the other.");
      return;
    }
    if (spec.measures.length >= maxSeries) {
      update(spec, `A chart shows up to ${maxSeries} measures. Take one off to add another.`);
      return;
    }
    update({ ...spec, measures: [...spec.measures, id] });
  }

  function setGrouping(shelf: "across" | "splitBy", id: string) {
    if (!findGrouping(id)) return;
    // The same grouping can't run across the chart and split it.
    const other = shelf === "across" ? "splitBy" : "across";
    const next = { ...spec, [shelf]: id, [other]: spec[other] === id ? null : spec[other] };
    if (shelf === "splitBy" && next.measures.length > 1) {
      update(
        { ...next, measures: next.measures.slice(0, 1) },
        "With a split, a chart shows one measure, so the others came off.",
      );
      return;
    }
    update(next);
  }

  /** A field dropped on, or clicked into, a shelf. A click picks the shelf: measures, then across, then the split. */
  function place(field: { type: "measure" | "grouping"; id: string }, shelf?: Shelf) {
    if (field.type === "measure") return addMeasure(field.id);
    const target = shelf === "measures" ? undefined : (shelf ?? (spec.across ? "splitBy" : "across"));
    if (target) setGrouping(target, field.id);
  }

  function remove(shelf: Shelf, id?: string) {
    if (shelf === "measures") update({ ...spec, measures: spec.measures.filter((other) => other !== id) });
    else update({ ...spec, [shelf]: null });
  }

  /** What the chart should show. It sets the boxes it needs, and the recommended chart. */
  function setIntent(intent: Intent) {
    const isTime = findGrouping(spec.across)?.is_time;
    let next: ChartSpec = { ...spec, intent, kind: null };
    if (intent === "trend") next = { ...next, across: "cohort_year" };
    if (intent === "parts" || intent === "rank") next = { ...next, splitBy: null, measures: next.measures.slice(0, 1) };
    if ((intent === "parts" || intent === "rank" || intent === "compare") && isTime) next = { ...next, across: null };
    if (intent === "parts" && !next.measures.some((id) => findMeasure(id)?.kind !== "rate"))
      next = { ...next, measures: ["share"] };
    update(next);
  }

  return {
    spec,
    setIntent,
    notice,
    place,
    remove,
    setKind: (kind: ChartKind) => update({ ...spec, kind }),
    load: (next: ChartSpec) => update(next),
    clear: () => update(emptySpec),
  };
}

export type ChartStudioState = ReturnType<typeof useChartStudio>;
