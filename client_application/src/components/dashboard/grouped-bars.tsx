import { BarList } from "@/components/charts/bar-list";
import { type GroupedBarsPanel, toBarListItems } from "@/lib/dashboards";

/** One measure across every student group, each kind of group under its own heading, with all students marked. */
export function GroupedBars({ panel }: { panel: GroupedBarsPanel }) {
  return (
    <div className="flex flex-col gap-5 @container">
      {panel.reference_display && (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <span aria-hidden className="h-3.5 w-0.5 rounded-full bg-foreground" />
          All students in this view: {panel.reference_display}
        </p>
      )}
      <div className="grid gap-x-8 gap-y-6 @lg:grid-cols-2 @4xl:grid-cols-4">
        {panel.groups.map((group) => (
          <div key={group.label} className="flex flex-col gap-3">
            <h3 className="text-xs font-medium text-muted-foreground">{group.label}</h3>
            <BarList
              items={toBarListItems(group.items)}
              max={panel.max_value}
              reference={panel.reference ?? undefined}
            />
          </div>
        ))}
      </div>
    </div>
  );
}
