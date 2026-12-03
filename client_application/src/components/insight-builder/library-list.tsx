"use client";

import { CategoryHeader } from "@/components/insight-builder/category-header";
import { MoveButtons } from "@/components/insight-builder/move-buttons";
import { PreviewButton } from "@/components/insight-builder/preview-sheet";
import { Pill } from "@/components/pill";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useChartOptions } from "@/hooks/use-chart-options";
import { findGrouping, findMeasure } from "@/lib/chart-studio";
import { type LibraryFilter, matchesFilter, statusLabels } from "@/lib/insight-builder";
import type { InsightCategory, InsightDefinition, InsightRecord } from "@/services/insight-library";

/** What the list can change. Renaming resolves true once the server has taken the name, so its box closes only then. */
export type LibraryActions = {
  onEdit: (record: InsightRecord) => void;
  onMoveInsight: (record: InsightRecord, step: -1 | 1) => void;
  onMoveInsightTo: (record: InsightRecord, categoryId: string) => void;
  onRenameCategory: (category: InsightCategory, name: string) => Promise<boolean>;
  onMoveCategory: (category: InsightCategory, step: -1 | 1) => void;
  onDeleteCategory: (category: InsightCategory) => void;
};

/**
 * The insights under their categories, in the order Student Insights lists them. Under "All" every category shows, empty
 * ones too, so they can be renamed, moved or deleted; under a filter only the insights it matches. Moving is only
 * offered under "All", where what's shown is the whole list: one step in a part of it would jump past hidden ones.
 */
export function LibraryList({
  categories,
  records,
  filter,
  busy,
  actions,
}: {
  categories: InsightCategory[];
  records: InsightRecord[];
  filter: LibraryFilter;
  busy: boolean;
  actions: LibraryActions;
}) {
  const canArrange = filter === "all";
  return categories.map((category, categoryIndex) => {
    const inCategory = records.filter((record) => record.category_id === category.id);
    const shown = inCategory.filter((record) => matchesFilter(record, filter));
    if (!canArrange && shown.length === 0) return null;
    return (
      <div key={category.id} className="flex flex-col gap-2">
        <CategoryHeader
          category={category}
          manage={canArrange}
          canMoveUp={categoryIndex > 0}
          canMoveDown={categoryIndex < categories.length - 1}
          disabled={busy}
          onRename={(name) => actions.onRenameCategory(category, name)}
          onMove={(step) => actions.onMoveCategory(category, step)}
          onDelete={() => actions.onDeleteCategory(category)}
        />
        {shown.length === 0 ? (
          <p className="rounded-2xl border border-dashed p-4 text-sm text-muted-foreground">
            Nothing here yet. Add an insight with New Student Insight, or move one in.
          </p>
        ) : (
          <ul className="flex flex-col divide-y rounded-2xl border">
            {shown.map((record) => {
              const place = inCategory.indexOf(record);
              return (
                <li key={record.id} className="flex flex-wrap items-center gap-3 p-4">
                  {/* The question keeps room to read; when the row runs out of width, its controls move under it. */}
                  <div className="flex min-w-0 grow basis-80 items-center gap-3">
                    {canArrange && (
                      <MoveButtons
                        label={record.definition.question}
                        canMoveUp={place > 0}
                        canMoveDown={place < inCategory.length - 1}
                        disabled={busy}
                        onMove={(step) => actions.onMoveInsight(record, step)}
                      />
                    )}
                    <span className="flex min-w-0 flex-1 flex-col gap-1">
                      <span className="font-medium">{record.definition.question}</span>
                      <RecipeLine definition={record.definition} />
                      {record.needs_attention && (
                        <span className="text-xs">Needs attention: {record.needs_attention}</span>
                      )}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    {/* Before Preview and Edit, so every row's status lines up in one column. */}
                    <Pill variant={record.status === "published" ? "solid" : "outline"} className="shrink-0">
                      {statusLabels[record.status]}
                    </Pill>
                    {categories.length > 1 && (
                      <MoveToCategory
                        record={record}
                        categories={categories}
                        disabled={busy}
                        onMove={actions.onMoveInsightTo}
                      />
                    )}
                    <PreviewButton record={record} category={category.name} />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="shrink-0"
                      onClick={() => actions.onEdit(record)}
                    >
                      Edit
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    );
  });
}

/** Another category for one insight, without opening the editor: it goes last there. */
function MoveToCategory({
  record,
  categories,
  disabled,
  onMove,
}: {
  record: InsightRecord;
  categories: InsightCategory[];
  disabled: boolean;
  onMove: (record: InsightRecord, categoryId: string) => void;
}) {
  const items = categories.map((category) => ({ value: category.id, label: category.name }));
  return (
    <Select
      items={items}
      value={record.category_id}
      disabled={disabled}
      onValueChange={(next) => next !== null && String(next) !== record.category_id && onMove(record, String(next))}
    >
      <SelectTrigger
        size="sm"
        className="w-auto min-w-44 shrink-0"
        aria-label={`Category for ${record.definition.question}`}
      >
        <SelectValue />
      </SelectTrigger>
      <SelectContent className="w-auto min-w-(--anchor-width)">
        {items.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** How it answers, in a line: "Retention and Persistence, across Cohort year", or its own SQL. */
function RecipeLine({ definition }: { definition: InsightDefinition }) {
  const options = useChartOptions();
  const { chart } = definition;
  const text = chart
    ? [
        chart.measures.map((id) => findMeasure(options, id)?.label ?? id).join(" and "),
        `across ${findGrouping(options, chart.across)?.label ?? chart.across}`,
        chart.split_by && `split by ${findGrouping(options, chart.split_by)?.label ?? chart.split_by}`,
      ]
        .filter(Boolean)
        .join(", ")
    : "Its own SQL";
  return <span className="text-xs text-muted-foreground">{text}</span>;
}
