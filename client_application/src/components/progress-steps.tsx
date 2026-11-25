"use client";

import { Check, Circle, LoaderCircle } from "lucide-react";

import { Panel } from "@/components/panel";
import { useNow } from "@/hooks/use-now";
import { formatElapsed } from "@/lib/timing";
import { cn } from "@/lib/utils";

/** What a step says while it runs, and once it's done. */
type StepWords = { doing: string; done: string };

/**
 * Work in steps, as it happens: the steps done with check marks, the one running with its own timer, and "Step 2 of
 * 4" when there's more than one. `current` is the running step's index; `since` is when it started.
 */
export function ProgressSteps({
  steps,
  current,
  since,
}: {
  steps: readonly StepWords[];
  current: number;
  since: number;
}) {
  const now = useNow();
  const count = steps.length > 1 ? `Step ${current + 1} of ${steps.length}` : null;

  return (
    <Panel aria-labelledby="progress-heading">
      <p id="progress-heading" className="text-xs font-medium text-muted-foreground tabular-nums">
        {[count, formatElapsed(now - since)].filter(Boolean).join(" · ")}
      </p>
      {/* Read out as each step starts; the timer isn't, so it doesn't repeat every second. */}
      <p role="status" className="sr-only">
        {count ? `${count}: ` : ""}
        {steps[current]?.doing}
      </p>
      <ol className="flex flex-col gap-3">
        {steps.map((words, index) => {
          const state = index < current ? "done" : index === current ? "doing" : "todo";
          return (
            <li
              key={words.doing}
              className={cn("flex items-center gap-3 text-sm", state === "todo" && "text-muted-foreground")}
            >
              <StepIcon state={state} />
              <span className={cn(state === "doing" && "font-medium")}>
                {state === "done" ? words.done : state === "doing" ? `${words.doing}…` : words.doing}
              </span>
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}

function StepIcon({ state }: { state: "done" | "doing" | "todo" }) {
  if (state === "done")
    return (
      <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-foreground text-background">
        <Check aria-hidden className="size-3" strokeWidth={3} />
      </span>
    );
  if (state === "doing") return <LoaderCircle aria-hidden className="size-5 shrink-0 animate-spin" />;
  return <Circle aria-hidden className="size-5 shrink-0 text-muted-foreground/50" />;
}
