import { describe, expect, test } from "bun:test";

import {
  choiceFromLink,
  cohortsLabel,
  difference,
  estimateFor,
  likelyRange,
  points,
  pointsRange,
  readingNotes,
  startingGoal,
  startingStudents,
  studentsFor,
  studentsNeeded,
  whatIfHref,
  workFor,
} from "@/lib/what-if";
import type { WhatIfAnswer } from "@/services/what-if";

// The server's worked example (tests/test_what_if.py): 80 completed and 58 came back; 120 didn't and 58 came back.
const gap = 58 / 80 - 58 / 120;
const answer = {
  rate: 0.58,
  didnt: { label: "Not completed", students: 120, reached: 58, rate: 58 / 120 },
  per_student: { value: gap / 200, low: 0.05 / 200, high: 0.4 / 200 },
} as WhatIfAnswer;

describe("estimateFor", () => {
  test("moving students adds their share of the gap, as the server does", () => {
    expect(estimateFor(answer, 0).value).toBeCloseTo(0.58);
    expect(estimateFor(answer, 20).value).toBeCloseTo(0.58 + 0.1 * gap);
    expect(estimateFor(answer, 120).value).toBeCloseTo(58 / 80);
  });

  test("its range stays inside 0 to 1", () => {
    const wide = { ...answer, per_student: { value: 0.01, low: -0.02, high: 0.02 } };
    const estimate = estimateFor(wide, 100);
    expect(estimate.low).toBe(0);
    expect(estimate.high).toBe(1);
  });
});

describe("studentsNeeded", () => {
  test("reaches the goal and no further", () => {
    const needed = studentsNeeded(answer, 0.65);
    expect(needed).not.toBeNull();
    expect(estimateFor(answer, needed!).value).toBeGreaterThanOrEqual(0.65);
    expect(estimateFor(answer, needed! - 1).value).toBeLessThan(0.65);
  });

  test("is 0 when already there, and null when the lever can't get there", () => {
    expect(studentsNeeded(answer, 0.5)).toBe(0);
    expect(studentsNeeded(answer, 0.8)).toBeNull();
    expect(studentsNeeded({ ...answer, per_student: { value: -0.001, low: -0.002, high: 0 } }, 0.6)).toBeNull();
  });
});

describe("Askme Planner", () => {
  test("students times the work each takes, both ways", () => {
    expect(workFor(20, 6.4)).toBe(128);
    expect(studentsFor(128, 6.4, 120)).toBe(20);
    expect(studentsFor(127, 6.4, 120)).toBe(19);
  });

  test("never more students than can move, and none without a measured amount", () => {
    expect(studentsFor(10_000, 6.4, 120)).toBe(120);
    expect(studentsFor(100, 0, 120)).toBe(0);
  });
});

describe("startingStudents", () => {
  const none = { students: null, goal: null, work: null };
  const planned = {
    ...answer,
    plan: { unit: "tutoring sessions", each: "sessions each", students: 40, per_student: 6.43, sql: "" },
  };

  test("starts a quarter of the way, or at the students a question named", () => {
    expect(startingStudents(answer, none)).toBe(30);
    expect(startingStudents(answer, { ...none, students: 20 })).toBe(20);
    expect(startingStudents(answer, { ...none, students: 500 })).toBe(120);
  });

  test("a goal starts at the students it takes; work on offer at the students it serves", () => {
    expect(startingStudents(answer, { ...none, goal: 0.65 })).toBe(studentsNeeded(answer, 0.65)!);
    expect(startingStudents(planned, { ...none, work: 128 })).toBe(Math.floor(128 / 6.4));
    // Work needs a lever Askme Planner counts.
    expect(startingStudents(answer, { ...none, work: 128 })).toBe(30);
  });
});

describe("startingGoal", () => {
  test("starts on a goal the lever can reach", () => {
    const goal = startingGoal(answer) / 100;
    expect(goal).toBeGreaterThan(answer.rate);
    expect(studentsNeeded(answer, goal)).not.toBeNull();
  });
});

describe("difference", () => {
  test("says which way and by how much, in whole points", () => {
    expect(difference(0.03)).toBe("3 points higher");
    expect(difference(-0.23)).toBe("23 points lower");
    expect(difference(0.012)).toBe("1 point higher");
    expect(difference(0.004)).toBe("about the same");
  });
});

describe("labels", () => {
  test.each([
    [0.223, "+22 points"],
    [-0.021, "−2 points"],
    [0.011, "+1 point"],
    [0.001, "0 points"],
  ])("%d reads as %s", (change, text) => expect(points(change)).toBe(text));

  test("a range of points says its unit once", () => {
    expect(pointsRange(0.051, 0.381)).toBe("+5 to +38 points");
    expect(pointsRange(-0.23, 0.29)).toBe("−23 to +29 points");
  });

  test("a likely range, unless both ends round the same", () => {
    expect(likelyRange({ value: 0.537, low: 0.5361, high: 0.5389 })).toBe("likely 53.6% to 53.9%");
    expect(likelyRange({ value: 0.537, low: 0.5366, high: 0.5374 })).toBeUndefined();
  });

  test("one cohort, or the years combined", () => {
    expect(cohortsLabel({ first_cohort_year: 2025, cohort_year: 2025 })).toBe("2025–26 cohort");
    expect(cohortsLabel({ first_cohort_year: 2023, cohort_year: 2025 })).toBe("2023–24 to 2025–26 cohorts");
    expect(cohortsLabel({ first_cohort_year: 2099, cohort_year: 2099 })).toBe("2099–00 cohort");
  });
});

describe("readingNotes", () => {
  const base: Parameters<typeof readingNotes>[0] = {
    did: { label: "Completed", students: 80, reached: 58, rate: 58 / 80 },
    didnt: { label: "Not completed", students: 120, reached: 58, rate: 58 / 120 },
    unknown_students: 0,
    lever: {
      id: "gateway_math_year_1",
      label: "Gateway math in year 1",
      group: "Completed",
      action: "completed gateway math in year 1",
      note: null,
      plans: null,
    },
  };

  test("always says what the estimate assumes, and nothing else when nothing applies", () => {
    expect(readingNotes(base)).toHaveLength(1);
    expect(readingNotes(base)[0]).toStartWith("Assumes");
  });

  test("names the students left out once they're a tenth of everyone", () => {
    expect(readingNotes({ ...base, unknown_students: 22 })).toHaveLength(1); // 22 of 222: under a tenth
    const [note] = readingNotes({
      ...base,
      unknown_students: 1168,
      did: { ...base.did, students: 1000 },
      didnt: { ...base.didnt, students: 444 },
    });
    expect(note).toBe(
      "1,168 of 2,612 students aren't counted: the data doesn't say whether they completed gateway math in year 1.",
    );
  });
});

describe("a what-if handed over by link", () => {
  const options = { outcomes: [{ id: "retention" }], levers: [{ id: "tutored" }] };

  test("carries its choices, and reads them back", () => {
    const href = whatIfHref({ outcome: "retention", lever: "tutored", students: 20 });
    expect(href).toBe("/askme-with-ai/what-if?lever=tutored&outcome=retention&students=20");
    const params = new URL(href, "http://localhost").searchParams;
    expect(choiceFromLink(params, options)).toEqual({ outcome: "retention", lever: "tutored", students: 20 });
  });

  test("leaves out an outcome or number it doesn't name, and ids that aren't options", () => {
    expect(whatIfHref({ outcome: "", lever: "tutored", students: null })).toBe("/askme-with-ai/what-if?lever=tutored");
    const params = new URLSearchParams({ outcome: "gender", lever: "tutored", students: "-3" });
    expect(choiceFromLink(params, options)).toEqual({ lever: "tutored" });
  });
});
