"use client";

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

type SelectChoice = { value: string; label: string };

/** A small label over a full-width select: the filters column and the upload form both use it. */
export function LabeledSelect({
  label,
  items,
  value,
  onValueChange,
}: {
  label: string;
  items: SelectChoice[];
  value: string | null;
  onValueChange: (value: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      <Select items={items} value={value} onValueChange={(next) => next !== null && onValueChange(String(next))}>
        <SelectTrigger className="w-full bg-background text-foreground">
          <SelectValue />
        </SelectTrigger>
        {/* As wide as its longest name, such as Native Hawaiian or Other Pacific Islander. */}
        <SelectContent className="w-auto min-w-(--anchor-width)">
          {items.map((item) => (
            <SelectItem key={item.value} value={item.value}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  );
}
