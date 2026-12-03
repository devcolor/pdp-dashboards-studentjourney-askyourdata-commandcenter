import type { DashboardStat } from "@/lib/dashboards";
import { cardSurfaceClasses } from "@/lib/surfaces";
import { cn } from "@/lib/utils";

/** Stat tiles across the top of a dashboard: two per row when narrow, four when there's room. */
export function StatGrid({ stats }: { stats: DashboardStat[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3 @2xl:grid-cols-4 group-data-[sheet]/report:gap-2">
      {stats.map((stat) => (
        <li
          key={stat.label}
          data-hidden={stat.hidden || undefined}
          className={cn(
            cardSurfaceClasses,
            "flex min-h-28 flex-col gap-1 p-4 @xl:p-5 group-data-[sheet]/report:min-h-0 group-data-[sheet]/report:gap-0.5 group-data-[sheet]/report:p-3.5",
          )}
        >
          <span
            className={cn(
              "font-semibold tracking-tight tabular-nums",
              // "10 or fewer students" is words, not a number: set to fit the tile.
              stat.hidden
                ? "text-base text-muted-foreground @xl:text-lg group-data-[sheet]/report:text-sm"
                : "text-2xl @xl:text-3xl group-data-[sheet]/report:text-xl",
            )}
          >
            {stat.value}
          </span>
          <span className="text-sm leading-snug font-medium group-data-[sheet]/report:text-xs">{stat.label}</span>
          <span className="text-xs text-muted-foreground group-data-[sheet]/report:text-[0.65rem]">{stat.detail}</span>
        </li>
      ))}
    </ul>
  );
}
