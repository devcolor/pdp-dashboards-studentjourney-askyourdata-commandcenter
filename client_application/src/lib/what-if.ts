/**
 * Askme What-If and Askme Planner on the page: the estimate as the slider moves, the students a goal takes, and the
 * work they take. The server measures the
 * gap and its range (server_application/app/services/what_if_math.py); moving k students changes the rate by
 * k × per_student, so the page redoes that one line without asking again.
 */

import { sectionTabHref } from "@/lib/sections";
import { cohortYearLabel } from "@/lib/utils";
import type { WhatIfAnswer, WhatIfChoice, WhatIfPlan, WhatIfRange, WhatIfStart } from "@/services/what-if";

const clamp = (rate: number) => Math.min(1, Math.max(0, rate));

/** Everyone's rate if `students` more were in the lever's group, with its range. */
export function estimateFor(answer: WhatIfAnswer, students: number): WhatIfRange {
  const { rate, per_student: each } = answer;
  return {
    value: rate + students * each.value,
    low: clamp(rate + students * each.low),
    high: clamp(rate + students * each.high),
  };
}

/** How many more students in the lever's group would bring the rate to `target`: 0 if it's there, null if it can't. */
export function studentsNeeded(answer: WhatIfAnswer, target: number): number | null {
  if (target <= answer.rate) return 0;
  if (answer.per_student.value <= 0) return null;
  const needed = Math.ceil((target - answer.rate) / answer.per_student.value - 1e-9);
  return needed <= answer.didnt.students ? needed : null;
}

/** Askme Planner's starting work per student: the measured amount, to a tenth; empty when too few were measured. */
export function startingEach(plan: WhatIfPlan): number | null {
  return plan.per_student === null ? null : Math.round(plan.per_student * 10) / 10;
}

/**
 * Where the slider starts: the students the work on offer serves, the students a goal takes, or the students a
 * question named; otherwise a quarter of the way, enough to see the estimate move.
 */
export function startingStudents(answer: WhatIfAnswer, start: WhatIfStart): number {
  const most = answer.didnt.students;
  const each = answer.plan && startingEach(answer.plan);
  const needed = start.goal === null ? null : studentsNeeded(answer, start.goal);
  if (start.work !== null && each) return studentsFor(start.work, each, most);
  if (needed) return needed;
  return start.students === null ? Math.max(1, Math.round(most / 4)) : Math.min(start.students, most);
}

/** Askme Planner: about how much work `students` take, at `each` per student. */
export function workFor(students: number, each: number): number {
  return Math.round(students * each);
}

/** Askme Planner, the other way: how many students `work` serves at `each` per student, up to `most`. */
export function studentsFor(work: number, each: number, most: number): number {
  return each > 0 ? Math.min(most, Math.floor(work / each + 1e-9)) : 0;
}

/** "61%", or "61.4%" where a tenth matters (an estimate a few students away). */
export function percent(rate: number, digits = 0): string {
  return `${(rate * 100).toFixed(digits)}%`;
}

/** "+22 points", "−2 points". */
export function points(change: number): string {
  const rounded = Math.round(change * 100);
  return `${rounded > 0 ? "+" : rounded < 0 ? "−" : ""}${Math.abs(rounded)} point${Math.abs(rounded) === 1 ? "" : "s"}`;
}

/** A difference in words: "3 points higher", "1 point lower", or "about the same" when it rounds to 0. */
export function difference(change: number): string {
  const rounded = Math.round(change * 100);
  if (rounded === 0) return "about the same";
  return `${Math.abs(rounded)} point${Math.abs(rounded) === 1 ? "" : "s"} ${rounded > 0 ? "higher" : "lower"}`;
}

/** "+5 to +38 points", "−23 to +29 points". */
export function pointsRange(low: number, high: number): string {
  return `${points(low).replace(/ points?$/, "")} to ${points(high)}`;
}

/** "likely 53.6% to 53.9%"; nothing when both ends read the same, since "about 53.7%" already says it. */
export function likelyRange({ low, high }: WhatIfRange): string | undefined {
  const [from, to] = [percent(low, 1), percent(high, 1)];
  return from === to ? undefined : `likely ${from} to ${to}`;
}

/** A first goal the lever can reach: halfway from today to everyone in the group, in whole percents. */
export function startingGoal(answer: WhatIfAnswer): number {
  const ceiling = estimateFor(answer, answer.didnt.students).value;
  const halfway = Math.ceil(((answer.rate + ceiling) / 2) * 100);
  return ceiling > answer.rate ? Math.min(halfway, Math.floor(ceiling * 100)) : Math.ceil(answer.rate * 100) + 5;
}

/** "2025–26 cohort", as dashboards name it, or "2023–24 to 2025–26 cohorts" when several are combined. */
export function cohortsLabel(answer: Pick<WhatIfAnswer, "first_cohort_year" | "cohort_year">): string {
  const { first_cohort_year: first, cohort_year: last } = answer;
  return first === last
    ? `${cohortYearLabel(last)} cohort`
    : `${cohortYearLabel(first)} to ${cohortYearLabel(last)} cohorts`;
}

/** Students the data can't place in either group are named beside the estimate from this share of everyone. */
const UNKNOWN_SHARE_NOTED = 0.1;

/**
 * What to keep in mind reading an answer, beside its estimate: students it leaves out, when they're many; that
 * combining cohorts averages over change; and, always, what the estimate assumes.
 */
export function readingNotes(answer: Pick<WhatIfAnswer, "did" | "didnt" | "unknown_students" | "lever">): string[] {
  const { did, didnt, unknown_students: unknown, lever } = answer;
  const everyone = did.students + didnt.students + unknown;
  return [
    unknown / everyone >= UNKNOWN_SHARE_NOTED &&
      `${unknown.toLocaleString()} of ${everyone.toLocaleString()} students aren't counted: the data doesn't say whether they ${lever.action}.`,
    "Assumes students who move perform like those already in the group; treat this as an upper estimate.",
  ].filter((note): note is string => Boolean(note));
}

/** The choices for combining cohorts: the latest alone, or the last few together for a steadier gap. */
export const COHORT_CHOICES = [
  { id: "1", label: "Latest cohort" },
  { id: "3", label: "Last 3" },
  { id: "5", label: "Last 5" },
] as const;

/** Askme What-If opened with these choices, as Askme Analyst hands a what-if over. */
export function whatIfHref({ outcome, lever, students }: WhatIfChoice): string {
  const params = new URLSearchParams({
    lever,
    ...(outcome && { outcome }),
    ...(students && { students: String(students) }),
  });
  return `${sectionTabHref("askme-with-ai", "what-if")}?${params}`;
}

/** The choices a link opened Askme What-If with, read back: nothing for a missing or unknown id. */
export function choiceFromLink(
  params: URLSearchParams,
  options: { outcomes: { id: string }[]; levers: { id: string }[] },
): Partial<WhatIfChoice> {
  const outcome = params.get("outcome");
  const lever = params.get("lever");
  const students = Number(params.get("students"));
  return {
    ...(outcome && options.outcomes.some((o) => o.id === outcome) && { outcome }),
    ...(lever && options.levers.some((l) => l.id === lever) && { lever }),
    ...(Number.isInteger(students) && students > 0 && { students }),
  };
}
