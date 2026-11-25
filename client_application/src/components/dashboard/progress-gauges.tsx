import { describeTargetLine, hasReachedTarget, type ProgressItem, toGaugePosition } from "@/lib/dashboards";
import { cn } from "@/lib/utils";

/**
 * Each measure as a fuel gauge: the bar is the value, a solid tick marks the target and a hollow one the
 * benchmark, with the gap to target in words. Without showTargetLine, the line naming the target, benchmark and gap is
 * left out.
 */
export function ProgressGauges({ items, showTargetLine = true }: { items: ProgressItem[]; showTargetLine?: boolean }) {
  return (
    <ul className="grid gap-x-8 gap-y-6 @2xl:grid-cols-2">
      {items.map((item) => (
        <li key={item.label} className="flex flex-col gap-2">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-sm">{item.label}</span>
            <span className="text-xl font-semibold tracking-tight tabular-nums">{item.display}</span>
          </div>
          <div className="relative h-2.5 rounded-full bg-muted" role="presentation">
            <div
              className={cn("h-full rounded-full", hasReachedTarget(item) ? "bg-chart-accent" : "bg-foreground")}
              style={{ width: toGaugePosition(item.value) }}
            />
            {item.target !== null && (
              <span
                aria-hidden
                className="absolute -top-1 h-4.5 w-0.5 -translate-x-1/2 rounded-full bg-foreground ring-2 ring-card"
                style={{ left: toGaugePosition(item.target) }}
              />
            )}
            {item.benchmark !== null && (
              <span
                aria-hidden
                className="absolute top-1/2 size-3 -translate-1/2 rounded-full border-2 border-foreground bg-card"
                style={{ left: toGaugePosition(item.benchmark) }}
              />
            )}
          </div>
          <TargetLine parts={describeTargetLine(item, showTargetLine)} />
        </li>
      ))}
    </ul>
  );
}

function TargetLine({ parts }: { parts: ReturnType<typeof describeTargetLine> }) {
  if (parts.length === 0) return null;
  return (
    <p className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
      {parts.map((part) => (
        <span key={part.text} className={cn(part.stressed && "font-medium text-foreground")}>
          {part.text}
        </span>
      ))}
    </p>
  );
}
