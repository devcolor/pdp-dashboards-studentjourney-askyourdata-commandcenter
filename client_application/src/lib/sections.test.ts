import { describe, expect, test } from "bun:test";

import { getSectionById, type Section, sections } from "@/content/sections";
import { buildFilterQuery, withCollegeQuery } from "@/lib/filters";
import {
  buildSectionTabBarItems,
  getBreadcrumbsForPath,
  getPageLinks,
  pageLinkKeepsFilters,
  showsJoinedSources,
  showsToolChips,
  tabAtCollege,
  tabsForCollege,
} from "@/lib/sections";

const studentJourney = getSectionById("student-journey");

/** Student Journey with one more tab, for Example College A and Example College B both, to try every answer. */
const withSharedTab: Section = {
  ...studentJourney,
  tabs: [...studentJourney.tabs, { slug: "shared-test", label: "Shared test", colleges: ["EXAMPLE_A", "EXAMPLE_B"] }],
};

const labels = (section: Section, college: "EXAMPLE_A" | "EXAMPLE_B" | "MOCK" | null) =>
  getPageLinks(section, college).map((link) => link.label);

describe("Student Journey's items are the chosen college's", () => {
  test("Example College A sees Tutoring, its orientation and class attendance views, then Resources & References", () => {
    expect(labels(studentJourney, "EXAMPLE_A")).toEqual([
      "Tutoring",
      "Orientation experience",
      "Class attendance and grades",
      "Resources & References",
    ]);
  });

  test("Example College B sees Tutoring, its activities view, then Resources & References", () => {
    expect(labels(studentJourney, "EXAMPLE_B")).toEqual(["Tutoring", "Activities", "Resources & References"]);
  });

  test("MockCollege sees Tutoring and Resources & References only", () => {
    expect(labels(studentJourney, "MOCK")).toEqual(["Tutoring", "Resources & References"]);
  });

  test("before the college is known, only the items every college has", () => {
    expect(labels(studentJourney, null)).toEqual(["Tutoring", "Resources & References"]);
  });

  test("a tab for two colleges shows for both, and not for a third", () => {
    expect(tabsForCollege(withSharedTab, "EXAMPLE_B").map((tab) => tab.slug)).toContain("shared-test");
    expect(tabsForCollege(withSharedTab, "MOCK").map((tab) => tab.slug)).not.toContain("shared-test");
  });

  test("the tab bar lists the same items", () => {
    const items = buildSectionTabBarItems(studentJourney, "/student-journey/tutoring", "", "EXAMPLE_B");
    expect(items.map((item) => item.id)).toEqual(["tutoring"]);
  });
});

describe("another college's view opened by its address", () => {
  const orientation = studentJourney.tabs.find((tab) => tab.slug === "orientation")!;
  const attendance = studentJourney.tabs.find((tab) => tab.slug === "attendance")!;
  const activities = studentJourney.tabs.find((tab) => tab.slug === "activities")!;
  const shared = withSharedTab.tabs.find((tab) => tab.slug === "shared-test")!;

  test("shows at its own college", () => {
    expect(tabAtCollege(orientation, "EXAMPLE_A")).toEqual({ status: "show" });
    expect(tabAtCollege(attendance, "EXAMPLE_A")).toEqual({ status: "show" });
    expect(tabAtCollege(activities, "EXAMPLE_B")).toEqual({ status: "show" });
  });

  test("never shows for another college, and names whose view it is", () => {
    for (const tab of [orientation, attendance]) {
      expect(tabAtCollege(tab, "EXAMPLE_B")).toEqual({ status: "other-colleges", collegeNames: ["Example College A"] });
      expect(tabAtCollege(tab, "MOCK")).toEqual({ status: "other-colleges", collegeNames: ["Example College A"] });
    }
    expect(tabAtCollege(activities, "EXAMPLE_A")).toEqual({
      status: "other-colleges",
      collegeNames: ["Example College B"],
    });
  });

  test("a tab for several colleges names them all", () => {
    expect(tabAtCollege(shared, "MOCK")).toEqual({
      status: "other-colleges",
      collegeNames: ["Example College A", "Example College B"],
    });
  });
});

describe("Student Journey in the left pane", () => {
  test("a sidebar link to another of its items keeps the filters", () => {
    const resources = getPageLinks(studentJourney, "EXAMPLE_A").at(-1)!;
    expect(pageLinkKeepsFilters(resources, "/student-journey/tutoring")).toBe(true);
  });

  test("a sidebar link into another section starts fresh", () => {
    const resources = getPageLinks(studentJourney, "EXAMPLE_A").at(-1)!;
    expect(pageLinkKeepsFilters(resources, "/leadership")).toBe(false);
  });
});

describe("the query Student Journey sends the server", () => {
  test("carries the chosen college as organization, with the filters", () => {
    const filterQuery = buildFilterQuery(studentJourney.filters, new URLSearchParams("cohort_year=2023"));
    expect(withCollegeQuery(filterQuery, "EXAMPLE_B")).toBe("organization=EXAMPLE_B&cohort_year=2023");
  });

  test("the chosen college replaces any organization already in the query", () => {
    expect(withCollegeQuery("organization=EXAMPLE_A", "MOCK")).toBe("organization=MOCK");
  });

  test("Organization isn't one of its filters", () => {
    expect(studentJourney.filters.map((filter) => filter.key)).not.toContain("organization");
  });

  test("it can narrow to full-time or part-time students", () => {
    expect(studentJourney.filters.map((filter) => filter.key)).toContain("enrollment_intensity");
  });

  test("its full-time and part-time choices are spelled as the records spell them", () => {
    // The server lists the values a college has ("Full-Time"), and only matching choices show.
    const intensity = studentJourney.filters.find((filter) => filter.key === "enrollment_intensity");
    expect(intensity?.options.map((option) => option.value)).toEqual(["Full-Time", "Part-Time", "Unknown"]);
  });
});

describe("the dashboard sections read the one chosen college", () => {
  const dashboardSections = (["student-profile", "student-support", "leadership"] as const).map(getSectionById);

  test("none has an Organization filter of its own", () => {
    for (const section of dashboardSections) {
      expect(section.readsChosenCollege).toBe(true);
      expect(section.filters.map((filter) => filter.key)).not.toContain("organization");
    }
  });

  test("each sends the chosen college as organization, with its filters", () => {
    for (const section of dashboardSections) {
      const filterQuery = buildFilterQuery(section.filters, new URLSearchParams("cohort_year=2023"));
      expect(withCollegeQuery(filterQuery, "EXAMPLE_B")).toBe("organization=EXAMPLE_B&cohort_year=2023");
    }
  });

  test("no section anywhere has an Organization filter", () => {
    expect(sections.flatMap((section) => section.filters).map((filter) => filter.key)).not.toContain("organization");
  });
});

describe("the joined-sources strip shows on Student Journey's Resources & References only", () => {
  test("Resources & References shows it", () => {
    expect(showsJoinedSources("student-journey", "resources")).toBe(true);
  });

  test("no other Student Journey tab shows it", () => {
    const others = studentJourney.tabs.filter((tab) => tab.slug !== "resources");
    expect(others.length).toBeGreaterThan(0);
    for (const tab of others) expect(showsJoinedSources("student-journey", tab.slug)).toBe(false);
  });

  test("another section's Overview doesn't show it", () => {
    expect(showsJoinedSources("leadership", "overview")).toBe(false);
  });
});

describe("the tool chips above the title", () => {
  test("Student Journey doesn't show them", () => {
    expect(showsToolChips("student-journey")).toBe(false);
  });

  test("the other tools sections still do", () => {
    const others = sections.filter((section) => section.tabsInSidebar && section.id !== "student-journey");
    expect(others.length).toBeGreaterThan(0);
    for (const section of others) expect(showsToolChips(section.id)).toBe(true);
  });
});

describe("getBreadcrumbsForPath in the sandbox", () => {
  test("names a sandbox page, and a page under it", () => {
    expect(getBreadcrumbsForPath("/sandbox/knowledge-library").map((crumb) => crumb.label)).toEqual([
      "Home",
      "Sandbox",
      "Knowledge Library",
    ]);
    expect(getBreadcrumbsForPath("/sandbox/knowledge-library/how-to-use-askme-what-if")).toEqual([
      { label: "Home", href: "/landing" },
      { label: "Sandbox", href: "/sandbox" },
      { label: "Knowledge Library", href: "/sandbox/knowledge-library" },
      { label: "Askme What-If · How to use" },
    ]);
  });

  test("an unknown sandbox page is just Sandbox", () => {
    expect(getBreadcrumbsForPath("/sandbox/knowledge-library/nope").map((crumb) => crumb.label)).toEqual([
      "Home",
      "Sandbox",
    ]);
  });
});
