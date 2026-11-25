"use client";

import { ArrowRight, CircleHelp, Gauge, Info, Target } from "lucide-react";
import { useId, useState } from "react";

import { Eyebrow } from "@/components/eyebrow";
import { Notice } from "@/components/notice";
import { Panel } from "@/components/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { KeepAsInsight } from "@/components/what-if/keep-as-insight";
import { Planner } from "@/components/what-if/planner";
import { getCollege } from "@/content/colleges";
import {
  cohortsLabel,
  difference,
  estimateFor,
  likelyRange,
  percent,
  pointsRange,
  readingNotes,
  startingGoal,
  startingStudents,
  studentsNeeded,
} from "@/lib/what-if";
import { cn } from "@/lib/utils";
import type { WhatIfAnswer, WhatIfGroup, WhatIfRange, WhatIfStart } from "@/services/what-if";

/** Moves as the slider does, unless the visitor asks for reduced motion. */
const GLIDE = "transition-[left,width] duration-300 ease-out motion-reduce:transition-none";

/**
 * The measured gap and the estimate for the students the slider moves, with why, a goal, what it would take (Askme
 * Planner, for a lever whose work the data measures), and how it was measured.
 */
export function WhatIfAnswerView({ answer, start }: { answer: WhatIfAnswer; start: WhatIfStart }) {
  const [students, setStudents] = useState(() => startingStudents(answer, start));
  const estimate = estimateFor(answer, students);

  return (
    <div className="grid items-start gap-6 motion-safe:animate-fade-up @4xl:grid-cols-[3fr_2fr]">
      <Estimate answer={answer} students={students} estimate={estimate} onStudents={setStudents} />
      <div className="flex flex-col gap-6">
        <Why answer={answer} />
        <Goal answer={answer} start={start.goal} onStudents={answer.plan ? setStudents : undefined} />
        {answer.plan && (
          <Planner answer={answer} plan={answer.plan} start={start.work} students={students} onStudents={setStudents} />
        )}
        <KeepAsInsight answer={answer} />
      </div>
      <HowMeasured answer={answer} className="@4xl:col-span-2" />
    </div>
  );
}

function Estimate({
  answer,
  students,
  estimate,
  onStudents,
}: {
  answer: WhatIfAnswer;
  students: number;
  estimate: WhatIfRange;
  onStudents: (students: number) => void;
}) {
  const sliderId = useId();
  const { outcome, lever, didnt } = answer;
  return (
    <Panel aria-labelledby={`${sliderId}-heading`} className="gap-5">
      <header className="flex flex-col gap-1">
        <Eyebrow>
          {outcome.label} · {cohortsLabel(answer)} · {getCollege(answer.college).name}
        </Eyebrow>
        <h2 id={`${sliderId}-heading`} className="text-lg font-semibold tracking-tight text-balance">
          What if more students {lever.action}?
        </h2>
      </header>

      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <Figure label="Today" value={percent(answer.rate, 1)} />
        <ArrowRight aria-hidden className="mb-3 size-5 text-muted-foreground" />
        <Figure
          label={`With ${students.toLocaleString()} more`}
          prefix="about"
          value={percent(estimate.value, 1)}
          detail={answer.clear_gap ? likelyRange(estimate) : "could go either way"}
          muted={!answer.clear_gap}
        />
      </div>

      <Meter today={answer.rate} estimate={estimate} />

      <div className="flex flex-col gap-2">
        <label htmlFor={sliderId} className="flex flex-wrap justify-between gap-2 text-sm">
          <span className="font-medium">Students who move</span>
          <span className="text-muted-foreground tabular-nums">
            {students.toLocaleString()} of {didnt.students.toLocaleString()} who haven&apos;t yet
          </span>
        </label>
        <input
          id={sliderId}
          type="range"
          min={0}
          max={didnt.students}
          value={students}
          onChange={(event) => onStudents(Number(event.target.value))}
          className="w-full accent-(--chart-accent)"
        />
      </div>

      {answer.clear_gap ? (
        <p className="text-sm text-balance">
          If {students.toLocaleString()} more students {lever.action}, {outcome.label.toLowerCase()} could be about{" "}
          <span className="font-semibold">{percent(estimate.value, 1)}</span>
          {answer.gap.value < 0 && ", lower than today: here, students in that group reach it less often"}.
        </p>
      ) : (
        <Notice role="note" className="flex gap-2">
          <CircleHelp aria-hidden className="mt-0.5 size-4 shrink-0" />
          <span>
            <span className="font-semibold">This gap could go either way</span> (
            {pointsRange(answer.gap.low, answer.gap.high)}).
            {answer.first_cohort_year === answer.cohort_year && " Try Last 3 or Last 5 for a steadier read."}
          </span>
        </Notice>
      )}
      <ul className="flex flex-col gap-1.5">
        {readingNotes(answer).map((note) => (
          <li key={note} className="flex gap-2 text-xs text-muted-foreground">
            <Info aria-hidden className="mt-0.5 size-3.5 shrink-0" />
            {note}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Figure({
  label,
  prefix,
  value,
  detail,
  muted = false,
}: {
  label: string;
  prefix?: string;
  value: string;
  detail?: string;
  /** Shown softer: a figure that could go either way. */
  muted?: boolean;
}) {
  return (
    <div className="flex flex-col">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={cn("text-4xl font-semibold tracking-tight tabular-nums", muted && "text-muted-foreground")}>
        {prefix && <span className="mr-1.5 text-base font-normal text-muted-foreground">{prefix}</span>}
        {value}
      </span>
      {detail && <span className="text-xs text-muted-foreground tabular-nums">{detail}</span>}
    </div>
  );
}

/**
 * Today's rate and the estimate on one scale, zoomed to where they are (its ends are labeled), with the estimate's
 * range as a band. The figures above say the same in words, so it's hidden from screen readers.
 */
function Meter({ today, estimate }: { today: number; estimate: WhatIfRange }) {
  const low = Math.max(0, Math.floor((Math.min(today, estimate.low) - 0.05) * 20) / 20);
  const high = Math.min(1, Math.ceil((Math.max(today, estimate.high) + 0.05) * 20) / 20);
  const at = (rate: number) => `${((rate - low) / (high - low)) * 100}%`;
  return (
    <div aria-hidden className="flex flex-col gap-1.5 pt-2">
      <div className="relative h-6">
        <div className="absolute inset-x-0 top-2 h-2 rounded-full bg-muted" />
        <div
          title={`Likely ${percent(estimate.low, 1)} to ${percent(estimate.high, 1)}`}
          className={cn("absolute top-2 h-2 rounded-full bg-chart-accent/30", GLIDE)}
          style={{ left: at(estimate.low), width: `calc(${at(estimate.high)} - ${at(estimate.low)})` }}
        />
        <div
          title={`Today ${percent(today)}`}
          className="absolute top-0.5 h-5 w-0.5 -translate-x-1/2 rounded-full bg-foreground"
          style={{ left: at(today) }}
        />
        <div
          title={`About ${percent(estimate.value, 1)}`}
          className={cn("absolute top-1 size-4 -translate-x-1/2 rounded-full bg-chart-accent ring-2 ring-card", GLIDE)}
          style={{ left: at(estimate.value) }}
        />
      </div>
      <div className="flex justify-between text-xs text-muted-foreground tabular-nums">
        <span>{percent(low)}</span>
        <span className="flex items-center gap-3">
          <span className="flex items-center gap-1">
            <span className="h-3 w-0.5 rounded-full bg-foreground" /> Today
          </span>
          <span className="flex items-center gap-1">
            <span className="size-2.5 rounded-full bg-chart-accent" /> Estimate
          </span>
        </span>
        <span>{percent(high)}</span>
      </div>
    </div>
  );
}

/** The measured gap behind the estimate: each group's rate, on a scale from 0. */
function Why({ answer }: { answer: WhatIfAnswer }) {
  const { gap, lever, outcome } = answer;
  return (
    <Panel aria-labelledby="what-if-why-heading" className="gap-4">
      <header className="flex items-center gap-2">
        <Gauge aria-hidden className="size-4 text-muted-foreground" />
        <h2 id="what-if-why-heading" className="font-semibold tracking-tight">
          How the two groups compare
        </h2>
      </header>
      <GroupBar group={answer.did} color="var(--series-1)" />
      <GroupBar group={answer.didnt} color="var(--series-2)" />
      <p className="text-sm text-balance">
        {outcome.label} is <span className="font-semibold">{difference(gap.value)}</span> for students who{" "}
        {lever.action} {Math.round(gap.value * 100) === 0 ? "as" : "than"} for the rest.
        {answer.clear_gap && (
          <span className="text-muted-foreground">
            {" "}
            Allowing for chance, the real difference is likely {pointsRange(gap.low, gap.high)}.
          </span>
        )}
      </p>
    </Panel>
  );
}

function GroupBar({ group, color }: { group: WhatIfGroup; color: string }) {
  return (
    <div
      className="flex flex-col gap-1.5"
      title={`${group.reached.toLocaleString()} of ${group.students.toLocaleString()} students`}
    >
      <p className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
        <span className="font-medium">{group.label}</span>
        <span className="tabular-nums">
          <span className="font-semibold">{percent(group.rate)}</span>{" "}
          <span className="text-xs text-muted-foreground">
            {group.reached.toLocaleString()} of {group.students.toLocaleString()} students
          </span>
        </span>
      </p>
      <div className="h-2.5 rounded-full bg-muted">
        <div className="h-full rounded-full" style={{ width: percent(group.rate, 1), background: color }} />
      </div>
    </div>
  );
}

/** How many students a goal takes, worked out from the same gap; with Askme Planner, a way to plan for them. */
function Goal({
  answer,
  start,
  onStudents,
}: {
  answer: WhatIfAnswer;
  /** A goal a question named, 0 to 1. */
  start: number | null;
  onStudents?: (students: number) => void;
}) {
  const inputId = useId();
  const [goal, setGoal] = useState(() =>
    String(start === null ? Math.min(100, startingGoal(answer)) : Math.round(start * 100)),
  );
  const target = Number(goal) / 100;
  const valid = goal !== "" && target > 0 && target <= 1;
  const needed = valid ? studentsNeeded(answer, target) : null;
  const ceiling = estimateFor(answer, answer.didnt.students).value;

  return (
    <Panel aria-labelledby={`${inputId}-heading`} className="gap-3">
      <header className="flex items-center gap-2">
        <Target aria-hidden className="size-4 text-muted-foreground" />
        <h2 id={`${inputId}-heading`} className="font-semibold tracking-tight">
          Set a goal
        </h2>
      </header>
      <label htmlFor={inputId} className="flex items-center gap-2 text-sm">
        {answer.outcome.label} of
        <Input
          id={inputId}
          type="number"
          inputMode="numeric"
          min={1}
          max={100}
          value={goal}
          onChange={(event) => setGoal(event.target.value)}
          className="w-20 tabular-nums"
        />
        %
      </label>
      <p role="status" className="text-sm text-balance">
        {!valid
          ? "Enter a goal from 1 to 100%."
          : needed === 0
            ? "Already there today."
            : needed === null
              ? `Not reachable with this lever alone; the maximum is about ${percent(ceiling)}.`
              : `About ${needed.toLocaleString()} more of the ${answer.didnt.students.toLocaleString()} who haven't yet.${answer.clear_gap ? "" : " The gap is uncertain, so this may not hold."}`}
      </p>
      {onStudents && valid && needed !== null && needed > 0 && (
        <Button variant="outline" size="sm" className="self-start" onClick={() => onStudents(needed)}>
          Plan these {needed.toLocaleString()} students
        </Button>
      )}
    </Panel>
  );
}

function HowMeasured({ answer, className }: { answer: WhatIfAnswer; className?: string }) {
  return (
    <details className={cn("group rounded-2xl border px-5 py-4", className)}>
      <summary className="cursor-pointer text-sm text-muted-foreground hover:text-foreground">
        How this was measured
      </summary>
      <div className="mt-4 flex flex-col gap-4">
        <table className="w-full text-sm tabular-nums">
          <thead className="text-left text-xs text-muted-foreground">
            <tr>
              <th className="py-1 font-normal">Group</th>
              <th className="py-1 text-right font-normal">Students</th>
              <th className="py-1 text-right font-normal">Reached {answer.outcome.label.toLowerCase()}</th>
              <th className="py-1 text-right font-normal">Rate</th>
            </tr>
          </thead>
          <tbody>
            {[answer.did, answer.didnt].map((group) => (
              <tr key={group.label} className="border-t">
                <td className="py-1.5">{group.label}</td>
                <td className="py-1.5 text-right">{group.students.toLocaleString()}</td>
                <td className="py-1.5 text-right">{group.reached.toLocaleString()}</td>
                <td className="py-1.5 text-right">{percent(group.rate, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="text-xs text-muted-foreground">
          {answer.outcome.label}: {answer.outcome.definition} {cohortsLabel(answer)}, students whose outcome is known.
          {answer.unknown_students > 0 &&
            ` ${answer.unknown_students.toLocaleString()} students are left out: the data doesn't say which group they're in.`}{" "}
          The range is a 95% interval for the gap. Groups under 10 students are never shown.
        </p>
        <pre className="overflow-x-auto rounded-xl bg-muted p-4 font-mono text-xs">{answer.sql}</pre>
        {answer.plan && (
          <>
            <p className="text-xs text-muted-foreground">
              Askme Planner: the {answer.plan.unit} students who {answer.lever.action} took in their first year, in the
              same cohorts, from the college&apos;s own upload.
            </p>
            <pre className="overflow-x-auto rounded-xl bg-muted p-4 font-mono text-xs">{answer.plan.sql}</pre>
          </>
        )}
      </div>
    </details>
  );
}
