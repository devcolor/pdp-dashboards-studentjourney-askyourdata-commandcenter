import { afterEach, describe, expect, mock, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";

import type { Dashboard } from "@/lib/dashboards";
import { getSectionById } from "@/content/sections";
import { buildPreview, type ReportSnapshot, shareableTabs, toReportSnapshot } from "@/lib/shared-pages";
import type { SharedPage } from "@/services/shared-pages";

// Next's fonts only load inside Next: the wordmark's, as a class name.
mock.module("next/font/google", () => ({ Monoton: () => ({ className: "font" }) }));
const { ReportDocument } = await import("@/components/share/shared-page");

const HIDDEN = { value: null, display: "10 or fewer students", student_count: null, small_group: false, hidden: true };

const dashboard: Dashboard = {
  name: "student-profile",
  student_count: 87,
  notes: [],
  stats: [
    { value: "71%", label: "Persistence", detail: "next fall", student_count: 80, hidden: false },
    { value: "10 or fewer students", label: "Within 3 years", detail: "", student_count: null, hidden: true },
  ],
  panels: [
    {
      kind: "bars",
      title: "Students by age group",
      caption: null,
      wide: false,
      empty_message: null,
      max_value: 100,
      items: [
        {
          label: "20 and younger",
          value: 64,
          display: "64%",
          student_count: 56,
          small_group: false,
          hidden: false,
          slot: 0,
        },
        { label: "Older than 24", ...HIDDEN, slot: 2 },
      ],
    },
    {
      kind: "trend",
      title: "Persistence by cohort",
      caption: "Left out, 10 or fewer students: 2021.",
      wide: true,
      empty_message: null,
      x_key: "cohort",
      series: [{ key: "persistence", label: "Persistence", dashed: false }],
      rows: [
        { cohort: "2020", persistence: 71 },
        { cohort: "2021", persistence: null },
        { cohort: "2022", persistence: 58 },
      ],
      student_counts: [{ persistence: 24 }, {}, { persistence: 31 }],
      hidden: [{ category: "2021", series: "persistence" }],
      target: null,
    },
    {
      kind: "progress",
      title: "Progress to target",
      caption: null,
      wide: true,
      empty_message: null,
      show_target_line: true,
      items: [
        {
          label: "Retention",
          ...HIDDEN,
          target: 60,
          target_display: "60%",
          benchmark: 55,
          benchmark_display: "55%",
        },
      ],
    },
  ],
};

const snapshot: ReportSnapshot = {
  title: "Student Overview",
  college: "Example College A",
  asOf: "2026-11-25T12:00:00Z",
  dataUpdatedAt: null,
  privacyRule: "Groups of 10 or fewer students are left out.",
  filters: {},
  tabs: [{ label: "Overview", dashboard }],
};

describe("a shared page", () => {
  const page = renderToStaticMarkup(<ReportDocument snapshot={snapshot} />);

  test("a hidden group reads '10 or fewer students', with no number of its own", () => {
    expect(page).toContain("Older than 24");
    expect(page).toContain("10 or fewer students");
    expect(page).toContain("64%");
  });

  test("a hidden measure keeps its target and benchmark, and says nothing about a gap", () => {
    expect(page).toContain("Target 60%");
    expect(page).not.toContain("points to target");
    expect(page).not.toContain("Target reached");
  });

  test("a hidden trend point is a gap, not a value, with a note under the chart saying why", () => {
    expect(page).toContain("2020: </span>71%");
    expect(page).toContain("2021: </span>—");
    expect(page).toContain("2022: </span>58%");
    expect(page).toMatch(/<figcaption[^>]*>Left out, 10 or fewer students: 2021\.<\/figcaption>/);
  });

  test("a hidden stat tile reads '10 or fewer students' under its label, set smaller than a number", () => {
    expect(page).toMatch(
      /<li[^>]*data-hidden="true"[^>]*><span[^>]*text-base[^>]*>10 or fewer students<\/span><span[^>]*>Within 3 years<\/span>/,
    );
    expect(page).toMatch(/<li[^>]*><span[^>]*text-2xl[^>]*>71%<\/span>/);
  });

  test("its footer states the rule the server applied", () => {
    expect(page).toContain("Groups of 10 or fewer students are left out. Synthetic data");
    expect(page).not.toContain("fewer than 10");
  });
});

describe("a shared page's filters line", () => {
  /** The line under the title, as text. */
  function filtersLine(filters: ReportSnapshot["filters"]): string | undefined {
    const page = renderToStaticMarkup(<ReportDocument snapshot={{ ...snapshot, filters }} />);
    return page.match(/<p[^>]*data-filters[^>]*>([^<]*)<\/p>/)?.[1];
  }

  test("an unfiltered page says it covers all students", () => {
    expect(filtersLine({})).toBe("All students");
  });

  test("a filtered page names each stored filter by the label the dashboards' filters use, in their order", () => {
    expect(filtersLine({ gender: "Female", cohort_year: "2023" })).toBe("Filtered: Cohort year 2023–24 · Female");
    expect(filtersLine({ first_generation: "true", enrollment_type: "Re-Admit" })).toBe(
      "Filtered: Re-Admit · First-gen",
    );
  });

  test("a value that could belong to several filters is named with its filter", () => {
    expect(filtersLine({ gender: "Unknown" })).toBe("Filtered: Gender Unknown");
  });

  test("a stored filter this page doesn't know is still named, so a filtered page never reads as all students", () => {
    expect(filtersLine({ cohort_year: "2023", campus: "North" })).toBe("Filtered: Cohort year 2023–24 · campus North");
  });

  test("the college isn't a filter: the header names it already", () => {
    expect(filtersLine({ organization: "EXAMPLE_A" })).toBe("All students");
  });

  test("a page opened from its link names the filters stored with it, as the API returns them", () => {
    const shared: SharedPage = {
      page: "Student Overview",
      college: "Example College A",
      filters: {
        organization: "EXAMPLE_A",
        cohort_year: 2023,
        gender: "Female",
        first_generation: false,
        age_group: null,
      },
      as_of: "2026-11-25T12:00:00Z",
      data_updated_at: null,
      expires_at: "2026-12-25T12:00:00Z",
      hidden_group_size: 10,
      privacy_rule: "Groups of 10 or fewer students are left out.",
      tabs: [{ label: "Overview", dashboard }],
    };
    const page = renderToStaticMarkup(<ReportDocument snapshot={toReportSnapshot(shared)} />);
    expect(page).toContain(">Filtered: Cohort year 2023–24 · Female · Not first-gen</p>");
  });

  const realFetch = globalThis.fetch;
  afterEach(() => {
    globalThis.fetch = realFetch;
  });

  test("the Share sheet's preview shows the same line, from the page's applied filters", async () => {
    // The dashboards' API answers with the dashboard; the line comes from the filters the link would be made with.
    globalThis.fetch = (async () =>
      new Response(JSON.stringify(dashboard), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })) as unknown as typeof fetch;
    const section = getSectionById("student-profile");
    const preview = await buildPreview(
      section,
      shareableTabs(section).slice(0, 1),
      "organization=EXAMPLE_A&cohort_year=2023&gender=Female&first_generation=false",
      "Example College A",
    );
    const page = renderToStaticMarkup(<ReportDocument snapshot={preview} />);
    expect(page).toContain(">Filtered: Cohort year 2023–24 · Female · Not first-gen</p>");
  });
});
