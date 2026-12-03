"use client";

import { Plus, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { MAX_BULLETS } from "@/lib/insight-builder";
import type { ChartNumber, WrittenBullet } from "@/services/insight-library";

/**
 * Up to three points about the chart, and the numbers they can use, each shown with what it reads as now: click one to
 * put it where the cursor is. The server fills them from the latest numbers each time someone asks; under each point,
 * it reads as people will see it.
 */
export function BulletsEditor({
  bullets,
  onChange,
  numbers,
  written,
}: {
  bullets: string[];
  onChange: (bullets: string[]) => void;
  /** The chart's numbers, from the preview; null until it has run. */
  numbers: ChartNumber[] | null;
  /** How each written point reads, from the preview; null until it has run. */
  written: WrittenBullet[] | null;
}) {
  const [focused, setFocused] = useState(0);
  const boxes = useRef<(HTMLTextAreaElement | null)[]>([]);
  // Where the caret goes after a number is added: which point, and where in it.
  const [caret, setCaret] = useState<{ index: number; at: number } | null>(null);
  useEffect(() => {
    if (!caret) return;
    boxes.current[caret.index]?.focus();
    boxes.current[caret.index]?.setSelectionRange(caret.at, caret.at);
  }, [caret]);

  const target = Math.min(focused, bullets.length - 1);
  const change = (index: number, text: string) =>
    onChange(bullets.map((bullet, position) => (position === index ? text : bullet)));

  function insert(token: string) {
    const box = boxes.current[target];
    const text = bullets[target];
    const start = box?.selectionStart ?? text.length;
    const end = box?.selectionEnd ?? text.length;
    const placeholder = `{${token}}`;
    change(target, text.slice(0, start) + placeholder + text.slice(end));
    setCaret({ index: target, at: start + placeholder.length });
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-4">
        {bullets.map((bullet, index) => (
          <div key={index} className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <label htmlFor={`bullet-${index}`} className="text-sm font-medium">
                Point {index + 1} of {MAX_BULLETS}
              </label>
              {bullets.length > 1 && (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove point ${index + 1}`}
                  onClick={() => onChange(bullets.filter((_, position) => position !== index))}
                >
                  <Trash2 />
                </Button>
              )}
            </div>
            <Textarea
              id={`bullet-${index}`}
              ref={(box) => {
                boxes.current[index] = box;
              }}
              value={bullet}
              onFocus={() => setFocused(index)}
              onChange={(event) => change(index, event.target.value)}
              aria-describedby={`bullet-${index}-reads`}
              placeholder="Say one thing the chart shows, like how it changed since the first year."
            />
            <ReadsAs id={`bullet-${index}-reads`} bullet={bullet} written={written} />
          </div>
        ))}
        {bullets.length < MAX_BULLETS ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="w-fit"
            onClick={() => onChange([...bullets, ""])}
          >
            <Plus aria-hidden />
            Add a point
          </Button>
        ) : (
          <p className="text-xs text-muted-foreground">
            {MAX_BULLETS} of {MAX_BULLETS} points: the most an answer has, so it stays quick to read.
          </p>
        )}
      </div>

      <ChartNumbers numbers={numbers} target={target} onPick={insert} />
    </div>
  );
}

/** How one point reads for the college now, or why it can't; waits for the preview to catch up with what's typed. */
function ReadsAs({ id, bullet, written }: { id: string; bullet: string; written: WrittenBullet[] | null }) {
  const template = bullet.trim();
  if (!template || !written) return null;
  const reading = written.find((item) => item.template === template);
  const [label, text] = !reading
    ? ["Reads as:", "Updating…"]
    : reading.problem
      ? ["Can’t fill this in:", reading.problem]
      : reading.note
        ? ["Not shown here:", reading.note]
        : ["Reads as:", reading.text];
  return (
    <p id={id} role="status" className="rounded-lg bg-muted px-3 py-2 text-sm">
      <span className="font-medium">{label}</span> {text}
    </p>
  );
}

/** The numbers a point can use, grouped by what they're about, each with what it reads as now. */
function ChartNumbers({
  numbers,
  target,
  onPick,
}: {
  numbers: ChartNumber[] | null;
  target: number;
  onPick: (token: string) => void;
}) {
  const groups = numbers ? Map.groupBy(numbers, (number) => number.group) : null;
  return (
    <section aria-labelledby="chart-numbers-heading" className="flex flex-col gap-2">
      <div>
        <h3 id="chart-numbers-heading" className="text-sm font-medium">
          Numbers from the chart
        </h3>
        <p className="text-xs text-muted-foreground">
          {groups
            ? `Click one to add it to point ${target + 1}, where the cursor is. It shows today's figure; Askme always uses the latest.`
            : "They appear once the chart has data."}
        </p>
      </div>
      {groups && (
        <div className="flex max-h-80 flex-col gap-3 overflow-y-auto">
          {[...groups].map(([group, items]) => (
            <div key={group} className="flex flex-col gap-1.5">
              <p className="text-xs font-medium text-muted-foreground">{group}</p>
              <ul className="flex flex-wrap gap-1.5">
                {items.map((number) => (
                  <li key={number.token}>
                    <button
                      type="button"
                      title={`Adds {${number.token}}`}
                      // Keeps the caret in the point while clicking, so the number goes where it was.
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => onPick(number.token)}
                      className="flex items-baseline gap-1.5 rounded-lg border px-2.5 py-1.5 text-left text-xs hover:border-foreground/40"
                    >
                      <span className="text-muted-foreground">{number.label}</span>
                      <span className="font-medium">{number.text}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
