"use client";

import { GripVertical, Plus, X } from "lucide-react";
import { useState } from "react";

import { useChartOptions } from "@/hooks/use-chart-options";
import type { ChartStudioState, Shelf } from "@/hooks/use-chart-studio";
import { cn } from "@/lib/utils";

export type FieldType = "measure" | "grouping";

/** Drag data carries the field's type in its MIME type, so a shelf can tell while dragging whether it fits. */
const dragType = (type: FieldType) => `application/x-chart-studio-${type}`;

type DragProps = {
  onPlace: ChartStudioState["place"];
  /** Which kind of field is being dragged, so the shelves that take it can light up. */
  onDragging: (type: FieldType | null) => void;
};

/** The fields to build from: drag one onto a shelf, or click it to drop it in the next free one. */
export function FieldList({ onPlace, onDragging }: DragProps) {
  const { measures, groupings } = useChartOptions();
  return (
    <div className="flex flex-col gap-6">
      <FieldGroup
        title="Measures"
        hint="What to chart: a rate, a share or a count"
        type="measure"
        fields={measures.map((measure) => ({ id: measure.id, label: measure.label, title: measure.definition }))}
        onPlace={onPlace}
        onDragging={onDragging}
      />
      <FieldGroup
        title="Groups"
        hint="Across the chart, or to split it"
        type="grouping"
        fields={groupings.map((grouping) => ({
          id: grouping.id,
          label: grouping.label,
          title: grouping.note ?? undefined,
        }))}
        onPlace={onPlace}
        onDragging={onDragging}
      />
    </div>
  );
}

function FieldGroup({
  title,
  hint,
  type,
  fields,
  onPlace,
  onDragging,
}: DragProps & {
  title: string;
  hint: string;
  type: FieldType;
  fields: { id: string; label: string; title?: string }[];
}) {
  return (
    <section aria-label={title} className="flex flex-col gap-2">
      <div>
        <h3 className="text-sm font-semibold">{title}</h3>
        <p className="text-xs text-muted-foreground">{hint}</p>
      </div>
      <ul className="flex flex-wrap gap-1.5 @3xl:flex-col @3xl:flex-nowrap">
        {fields.map((field) => (
          <li key={field.id}>
            <button
              type="button"
              draggable
              title={field.title}
              onDragStart={(event) => {
                event.dataTransfer.setData(dragType(type), field.id);
                event.dataTransfer.effectAllowed = "copy";
                onDragging(type);
              }}
              onDragEnd={() => onDragging(null)}
              onClick={() => onPlace({ type, id: field.id })}
              className={cn(
                "group flex w-full cursor-grab items-center gap-1.5 rounded-lg border bg-card px-2.5 py-1.5 text-left text-sm transition-colors active:cursor-grabbing",
                "hover:border-foreground/40",
                type === "measure" && "font-medium",
              )}
            >
              <GripVertical aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />
              <span className="flex-1">{field.label}</span>
              <Plus aria-hidden className="size-3.5 shrink-0 text-muted-foreground opacity-0 group-hover:opacity-100" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** A place on the chart that fields go: shows what's on it, takes drops of the right type, and lets each come off. */
export function ShelfBox({
  shelf,
  step,
  label,
  hint,
  accepts,
  items,
  capacity,
  dragging,
  onPlace,
  onRemove,
}: {
  shelf: Shelf;
  /** Its number in the order to fill the shelves. */
  step: number;
  label: string;
  /** What goes here, while it's empty: "a measure", "a group". */
  hint: string;
  accepts: FieldType;
  items: { id: string; label: string }[];
  /** How many it holds. A full one-field shelf replaces what's on it. */
  capacity: number;
  dragging: FieldType | null;
  onPlace: ChartStudioState["place"];
  onRemove: (id: string) => void;
}) {
  const [isOver, setIsOver] = useState(false);
  const fits = (event: React.DragEvent) => event.dataTransfer.types.includes(dragType(accepts));
  const isTarget = dragging === accepts;
  const slotText =
    items.length === 0
      ? `Drop ${hint} here`
      : items.length < capacity
        ? `+ Drop another ${hint.replace(/^an? /, "")}`
        : "Drop to replace";

  return (
    <div
      onDragOver={(event) => {
        if (!fits(event)) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
        setIsOver(true);
      }}
      onDragLeave={() => setIsOver(false)}
      onDrop={(event) => {
        setIsOver(false);
        const id = event.dataTransfer.getData(dragType(accepts));
        if (!id) return;
        event.preventDefault();
        onPlace({ type: accepts, id }, shelf);
      }}
      className={cn(
        "flex min-h-24 flex-col gap-2 rounded-xl border p-3 transition-all",
        isOver
          ? "border-foreground bg-muted ring-2 ring-foreground"
          : isTarget && "border-foreground ring-1 ring-foreground/40",
      )}
    >
      <p className="flex items-center gap-2 text-xs font-medium">
        <span
          aria-hidden
          className="flex size-5 items-center justify-center rounded-full bg-foreground text-[11px] font-semibold text-background"
        >
          {step}
        </span>
        {label}
      </p>
      <ul className="flex flex-wrap items-center gap-1.5">
        {items.map((item) => (
          <li key={item.id}>
            <span className="inline-flex items-center gap-1 rounded-full bg-foreground py-0.5 pr-1 pl-2.5 text-xs font-medium text-background">
              {item.label}
              <button
                type="button"
                onClick={() => onRemove(item.id)}
                aria-label={`Take ${item.label} off ${label}`}
                className="rounded-full p-0.5 hover:bg-background/20"
              >
                <X aria-hidden className="size-3" />
              </button>
            </span>
          </li>
        ))}
        <li
          aria-hidden
          className={cn(
            "rounded-full border border-dashed px-2.5 py-0.5 text-xs transition-colors",
            items.length === 0 && "flex-1 rounded-lg py-2 text-center",
            isOver || isTarget
              ? "border-foreground text-foreground"
              : "border-muted-foreground/50 text-muted-foreground",
          )}
        >
          {slotText}
        </li>
      </ul>
    </div>
  );
}
