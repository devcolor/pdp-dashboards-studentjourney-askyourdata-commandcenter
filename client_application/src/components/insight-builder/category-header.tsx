"use client";

import { Check, Pencil, Trash2, X } from "lucide-react";
import { useState } from "react";

import { MoveButtons } from "@/components/insight-builder/move-buttons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { InsightCategory } from "@/services/insight-library";

/**
 * A category's name over its insights, with what an analyst can do to it: rename, move up or down, and delete once
 * nothing is in it. Without `manage` it's just the name.
 */
export function CategoryHeader({
  category,
  manage,
  canMoveUp,
  canMoveDown,
  disabled,
  onRename,
  onMove,
  onDelete,
}: {
  category: InsightCategory;
  manage: boolean;
  canMoveUp: boolean;
  canMoveDown: boolean;
  disabled: boolean;
  /** Resolves true when the new name was saved, so the box closes only then. */
  onRename: (name: string) => Promise<boolean>;
  onMove: (step: -1 | 1) => void;
  onDelete: () => void;
}) {
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState(category.name);

  if (!manage) return <h3 className="text-sm font-semibold">{category.name}</h3>;

  if (renaming)
    return (
      <form
        className="flex items-center gap-2"
        onSubmit={async (event) => {
          event.preventDefault();
          const next = name.trim();
          if (!next || next === category.name || (await onRename(next))) setRenaming(false);
        }}
      >
        <Input
          value={name}
          onChange={(event) => setName(event.target.value)}
          aria-label={`New name for ${category.name}`}
          maxLength={80}
          autoFocus
          className="h-9 max-w-xs"
        />
        <Button type="submit" variant="outline" size="icon-sm" aria-label="Save the name" disabled={disabled}>
          <Check aria-hidden />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Cancel renaming"
          onClick={() => {
            setName(category.name);
            setRenaming(false);
          }}
        >
          <X aria-hidden />
        </Button>
      </form>
    );

  const held = category.insight_count;
  return (
    <div className="flex items-center gap-1">
      <h3 className="text-sm font-semibold">{category.name}</h3>
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={`Rename ${category.name}`}
        disabled={disabled}
        onClick={() => {
          setName(category.name);
          setRenaming(true);
        }}
      >
        <Pencil aria-hidden />
      </Button>
      <MoveButtons
        label={category.name}
        canMoveUp={canMoveUp}
        canMoveDown={canMoveDown}
        disabled={disabled}
        onMove={onMove}
      />
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={`Delete ${category.name}`}
        title={
          held > 0
            ? `It still holds ${held} insight${held === 1 ? "" : "s"}, retired ones included. Move them to another category first.`
            : "Delete this empty category"
        }
        disabled={disabled || held > 0}
        onClick={onDelete}
      >
        <Trash2 aria-hidden />
      </Button>
    </div>
  );
}
