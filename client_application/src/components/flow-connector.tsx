import { cn } from "@/lib/utils";

type FlowDirection = "vertical" | "responsive";

type FlowConnectorProps = {
  /**
   * "vertical" runs top to bottom and stretches to fill its column. "responsive" runs top to bottom on
   * small screens and left to right from the lg breakpoint up.
   */
  direction?: FlowDirection;
  /** Plays the dot once each time this changes, e.g. once per request. Leave it out to keep the dot flowing. */
  trigger?: number;
  /** False draws a dimmed line with no dot: nothing flows here, e.g. past a step that failed. */
  isActive?: boolean;
  className?: string;
};

const lineClasses: Record<FlowDirection, string> = {
  vertical: "w-px flex-1",
  responsive: "h-8 w-px self-center @3xl:h-px @3xl:w-10",
};

const dotPositionClasses: Record<FlowDirection, string> = {
  vertical: "left-1/2",
  responsive: "@max-3xl:left-1/2 @3xl:top-1/2",
};

const flowingDotClasses: Record<FlowDirection, string> = {
  vertical: "motion-safe:animate-flow-y",
  responsive: "motion-safe:@max-3xl:animate-flow-y motion-safe:@3xl:animate-flow-x",
};

const onceDotClasses: Record<FlowDirection, string> = {
  vertical: "motion-safe:animate-travel-y",
  responsive: "motion-safe:@max-3xl:animate-travel-y motion-safe:@3xl:animate-travel-x",
};

/** A line between two things, with a dot moving along it: data flowing from the first to the second. */
export function FlowConnector({ direction = "vertical", trigger, isActive = true, className }: FlowConnectorProps) {
  const dotAnimation = trigger === undefined ? flowingDotClasses[direction] : onceDotClasses[direction];
  return (
    <span
      aria-hidden
      className={cn(
        "relative block shrink-0 transition-colors duration-500",
        isActive ? "bg-foreground/30" : "bg-foreground/10",
        lineClasses[direction],
        className,
      )}
    >
      {isActive && (
        <span
          key={trigger}
          className={cn(
            "absolute size-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-foreground opacity-0",
            dotPositionClasses[direction],
            dotAnimation,
          )}
        />
      )}
    </span>
  );
}
