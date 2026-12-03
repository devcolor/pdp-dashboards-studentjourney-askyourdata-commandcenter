import type { LucideIcon } from "lucide-react";

import { FlowConnector } from "@/components/flow-connector";
import { IconTile } from "@/components/icon-tile";
import { Pill } from "@/components/pill";

/** One step in a lane: what happens, and where it runs ("College's computer", "Server"...). */
type ProcessStep = { icon: LucideIcon; title: string; detail: string; place: string };

/** A stage of a process (Ingestion, Transformation...), with its steps in order. */
export type ProcessLane = { key: string; title: string; summary: string; steps: ProcessStep[] };

/** Where a step runs. `highlight` marks the place that matters most, e.g. the only one with real IDs. */
export function PlacePill({ place, highlight = false }: { place: string; highlight?: boolean }) {
  return <Pill variant={highlight ? "solid" : "outline"}>{place}</Pill>;
}

type ProcessLanesProps = {
  lanes: ProcessLane[];
  /** Names the diagram for screen readers, e.g. "Upload process". */
  label: string;
  /** The place to highlight on every step that runs there. */
  highlightPlace?: string;
};

/**
 * A process as lanes of steps, side by side from lg up and stacked on a phone, with data flowing between them.
 * For the process pages: each passes its own lanes.
 */
export function ProcessLanes({ lanes, label, highlightPlace }: ProcessLanesProps) {
  return (
    <ol className="flex flex-col @3xl:flex-row @3xl:items-stretch" aria-label={label}>
      {lanes.map((lane, index) => (
        <li key={lane.key} className="flex flex-col @3xl:flex-1 @3xl:flex-row">
          <div className="flex flex-1 flex-col gap-4 rounded-2xl border bg-card p-4">
            <div className="flex flex-col gap-1">
              <span className="text-xs text-muted-foreground">Step {index + 1}</span>
              <h3 className="text-lg font-semibold">{lane.title}</h3>
              <p className="text-sm text-muted-foreground">{lane.summary}</p>
            </div>
            <ol className="flex flex-col gap-3">
              {lane.steps.map((step) => (
                <li key={step.title} className="flex gap-3">
                  <IconTile icon={step.icon} className="size-8 rounded-lg" />
                  <div className="flex min-w-0 flex-col gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium">{step.title}</span>
                      <PlacePill place={step.place} highlight={step.place === highlightPlace} />
                    </div>
                    <p className="text-xs text-muted-foreground">{step.detail}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
          {index < lanes.length - 1 && <FlowConnector direction="responsive" />}
        </li>
      ))}
    </ol>
  );
}
