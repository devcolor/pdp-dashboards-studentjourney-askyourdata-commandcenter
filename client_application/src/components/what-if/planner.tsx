"use client";

import { ClipboardList } from "lucide-react";
import { useId, useState } from "react";

import { Panel } from "@/components/panel";
import { Input } from "@/components/ui/input";
import { startingEach, studentsFor, workFor } from "@/lib/what-if";
import type { WhatIfAnswer, WhatIfPlan } from "@/services/what-if";

/**
 * Askme Planner: what the students the slider moves would take, at the work each tutored student took in the college's
 * own data; or, from the work the college can offer, how many students that serves, which moves the slider.
 */
export function Planner({
  answer,
  plan,
  start,
  students,
  onStudents,
}: {
  answer: WhatIfAnswer;
  plan: WhatIfPlan;
  /** Work on offer a question named: the slider already starts at the students it serves. */
  start: number | null;
  students: number;
  onStudents: (students: number) => void;
}) {
  const id = useId();
  const measured = plan.per_student;
  const [each, setEach] = useState(() => String(startingEach(plan) ?? ""));
  const [offer, setOffer] = useState(start === null ? "" : String(start));
  const perStudent = Number(each);
  const valid = each !== "" && perStudent > 0;

  function offerWork(value: string) {
    setOffer(value);
    if (valid && value !== "") onStudents(studentsFor(Number(value), perStudent, answer.didnt.students));
  }

  return (
    <Panel aria-labelledby={`${id}-heading`} className="gap-3">
      <header className="flex items-center gap-2">
        <ClipboardList aria-hidden className="size-4 text-muted-foreground" />
        <h2 id={`${id}-heading`} className="font-semibold tracking-tight">
          Askme Planner
        </h2>
      </header>
      {measured === null ? (
        <p className="text-sm text-balance text-muted-foreground">
          Too few students in these cohorts to say how many {plan.unit} each takes. Try Last 3 or Last 5.
        </p>
      ) : (
        <>
          <label htmlFor={`${id}-each`} className="flex flex-wrap items-center gap-2 text-sm">
            <Input
              id={`${id}-each`}
              type="number"
              inputMode="decimal"
              min={0}
              step={0.1}
              value={each}
              onChange={(event) => setEach(event.target.value)}
              className="w-20 tabular-nums"
            />
            {plan.each}
          </label>
          <p className="text-xs text-muted-foreground">
            Measured: {measured.toFixed(1)} {plan.each}, across {plan.students.toLocaleString()} students who{" "}
            {answer.lever.action}.
          </p>
          <p role="status" className="text-sm text-balance">
            {valid ? (
              <>
                {students.toLocaleString()} more students × {each} ≈{" "}
                <span className="font-semibold">
                  {workFor(students, perStudent).toLocaleString()} {plan.unit}
                </span>
                .
              </>
            ) : (
              `Enter the ${plan.each} to plan with.`
            )}
          </p>
          <label htmlFor={`${id}-offer`} className="flex flex-wrap items-center gap-2 text-sm">
            Or start from what you can offer:
            <Input
              id={`${id}-offer`}
              type="number"
              inputMode="numeric"
              min={0}
              value={offer}
              onChange={(event) => offerWork(event.target.value)}
              disabled={!valid}
              className="w-24 tabular-nums"
            />
            {plan.unit}
          </label>
        </>
      )}
    </Panel>
  );
}
