/**
 * The app frame's sections: sidebar items, their tabs and their filters. Each institution's copy of the kit
 * keeps the sections it needs and edits the wording here, not in the components.
 */

import {
  Activity,
  BookOpenCheck,
  BookUser,
  BotMessageSquare,
  ChartColumn,
  ChartNoAxesCombined,
  DatabaseZap,
  Landmark,
  type LucideIcon,
  MessageCircle,
  MessageCircleQuestionMark,
  MessagesSquare,
  Route,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  SquareTerminal,
  Table2,
  Upload,
  UserCog,
  UserPlus,
  UsersRound,
} from "lucide-react";

import type { CollegeCode } from "@/content/colleges";
import type { Need } from "@/lib/access";
import type { DashboardName } from "@/lib/dashboards";
import { cohortYearLabel } from "@/lib/utils";

export type SectionId =
  | "student-support"
  | "leadership"
  | "askme"
  | "askme-with-ai"
  | "student-journey"
  | "student-profile"
  | "analyst-workspace"
  | "command-center";

export type SectionTab = {
  /** The tab's address under its section, e.g. "gateway-completion". The first tab lives at the section root. */
  slug: string;
  label: string;
  /** What this tab shows, under the tab bar; for a tab not built yet, what it will show and what it's waiting on. */
  description?: string;
  /** The API dashboard it draws. Tabs without one are drawn by section-tab-content.tsx or a placeholder. */
  dashboard?: DashboardName;
  /** In a tools section: its icon in the sidebar. */
  icon?: LucideIcon;
  /** Not built yet: the page's header says "Under construction" in place of the description. */
  underConstruction?: boolean;
  /**
   * In a tools section: the slug of the tool this tab belongs to. It isn't a link in the sidebar of its own; it's a
   * tab in that tool's tab bar, and the tool stays lit while it's open.
   */
  under?: string;
  /** In a tools section: a thin line above it in the sidebar, starting a group of its tools. */
  startsGroup?: boolean;
  /** The tab's name in its tool's tab bar, when it differs from the tool's name, e.g. "Upload a file". */
  tabLabel?: string;
  /**
   * The colleges this tab is for: it shows only while one of them is chosen in the college selector. Unset, it's
   * for every college. Student Journey's views each belong to the college that asked for them.
   */
  colleges?: CollegeCode[];
  /**
   * What opening it needs, on top of what its section needs (lib/access.ts). Analyst Workspace has no need of its
   * own: each of its tools names one.
   */
  needs?: Need;
  /** It answers with AI: while AI is off for the college, its sidebar link says "AI off" (it still opens). */
  usesAi?: boolean;
  /** Still being tried out: its sidebar link and page header say "Experimental", as a whole section can. */
  experimental?: boolean;
};

export type FilterOption = { value: string; label: string };

export type SectionFilter = {
  /** The URL query key, and the API's: e.g. "gender" in ?gender=Female. */
  key: string;
  label: string;
  /** Values exactly as the API and the AR cohort records spell them. */
  options: FilterOption[];
  /**
   * Set for a required choice: it has no "All", this value applies until another is chosen, and it isn't a
   * chip.
   */
  defaultValue?: string;
};

export type Section = {
  id: SectionId;
  label: string;
  /** The heading on the section's own page, when it differs from `label` (its name in the sidebar and breadcrumb). */
  title?: string;
  href: string;
  icon: LucideIcon;
  /** One line under the page's title. Optional: some pages lead with their tabs. */
  description?: string;
  /** At least one; the first is the section's landing. The tab bar shows only when there are two or more. */
  tabs: SectionTab[];
  /** Shared by every tab in the section, so switching tabs keeps them. */
  filters: SectionFilter[];
  /** An Ask button at the top right of the section's header. */
  showsAskButton?: boolean;
  /**
   * Its tabs are tools: each is its own page and its own link in the sidebar, titled with the
   * tool's name. Its tab bar shows only a tool's own tabs (those `under` it), so most tools have none.
   */
  tabsInSidebar?: boolean;
  /**
   * Its pages show the college chosen in the college selector in the top bar, sent to the server as `organization`.
   * No section has a college filter of its own: colleges' data isn't combined without their permission.
   */
  readsChosenCollege?: boolean;
  /** Wider than the usual reading width on large screens, for wide tables: up to 80% or 72% of the window. */
  width?: "80vw" | "72vw";
  /**
   * What opening any of its pages needs: a permission from the person's roles, or an AI feature given to them
   * (lib/access.ts). Unset, it's for anyone signed in. The sidebar shows only what the person can open, and RequirePermission
   * says so on a page they can't. Refusing requests is the server's job, with the same permissions
   * (server_application/app/core/access.py).
   */
  needs?: Need;
  /** Still an experiment: marked "Experimental" in the sidebar and its header. It runs everywhere; who has it is up to AI Settings. */
  experimental?: boolean;
};

function optionsFromValues(values: string[]): FilterOption[] {
  return values.map((value) => ({ value, label: value }));
}

/** Every filter the AR cohort records support. Sections pick the ones they need. */
const filterDefinitions = {
  cohortYear: {
    key: "cohort_year",
    label: "Cohort year",
    options: [2020, 2021, 2022, 2023, 2024, 2025].map((year) => ({
      value: String(year),
      label: cohortYearLabel(year),
    })),
  },
  entryTerm: {
    key: "cohort_term",
    label: "Entry term",
    options: optionsFromValues(["Fall", "Winter", "Spring", "Summer"]),
  },
  enrollmentType: {
    key: "enrollment_type",
    label: "Enrollment type",
    options: optionsFromValues(["First-Time", "Transfer-In", "Re-Admit", "Continuing"]),
  },
  enrollmentIntensity: {
    key: "enrollment_intensity",
    label: "Enrollment intensity",
    options: optionsFromValues(["Full-Time", "Part-Time", "Unknown"]),
  },
  gender: { key: "gender", label: "Gender", options: optionsFromValues(["Female", "Male", "Non-Binary", "Unknown"]) },
  raceEthnicity: {
    key: "race_ethnicity",
    label: "Race and ethnicity",
    options: optionsFromValues([
      "American Indian or Alaska Native",
      "Two or More Races",
      "White",
      "Hispanic or Latino",
      "Black or African American",
      "Asian",
      "Native Hawaiian or Other Pacific Islander",
      "Unknown",
    ]),
  },
  ageGroup: {
    key: "age_group",
    label: "Age group",
    options: optionsFromValues(["20 and younger", "21 to 24", "Older than 24", "Unknown"]),
  },
  firstGeneration: {
    key: "first_generation",
    label: "First-gen",
    options: [
      { value: "true", label: "First-gen" },
      { value: "false", label: "Not first-gen" },
      { value: "unknown", label: "Unknown" },
    ],
  },
  courseModality: {
    key: "course_modality",
    label: "Course modality",
    options: optionsFromValues(["Online", "On campus", "Hybrid", "Unknown"]),
  },
} satisfies Record<string, SectionFilter>;

type FilterName = keyof typeof filterDefinitions;

/** Every section filter, in the order the filters panel lists them. */
export const allSectionFilters: SectionFilter[] = Object.values(filterDefinitions);

function pickFilters(...names: FilterName[]): SectionFilter[] {
  return names.map((name) => filterDefinitions[name]);
}

function overviewTab(dashboard: DashboardName, description: string): SectionTab {
  return { slug: "overview", label: "Overview", description, dashboard };
}

/**
 * In the sidebar's order: who the students are, the dashboards the colleges asked for (Student Support, which
 * Example College B's brief calls Faculty, and Leadership from Example College B; the Student Journey and Ask from
 * Example College A), the tools for working with the data, then the reference pages. Tabs within each follow the priorities the colleges set in discovery.
 */
export const sections: Section[] = [
  {
    id: "student-profile",
    label: "Student Overview",
    href: "/student-profile",
    icon: UsersRound,
    description: "Who your students are, and the early momentum that predicts finishing.",
    tabs: [
      overviewTab("student-profile", "Enrollment, demographics, first-gen status and age."),
      {
        slug: "momentum-metrics",
        label: "Momentum metrics",
        description:
          "Early signs in year 1 that predict finishing: credit accumulation, gateway math and English, and persistence.",
        dashboard: "momentum-metrics",
      },
    ],
    readsChosenCollege: true,
    filters: [
      ...pickFilters(
        "cohortYear",
        "entryTerm",
        "enrollmentType",
        "enrollmentIntensity",
        "gender",
        "raceEthnicity",
        "ageGroup",
        "firstGeneration",
      ),
    ],
    needs: "dashboards.student",
  },
  {
    id: "student-support",
    label: "Student Support",
    title: "Faculty",
    href: "/student-support",
    icon: BookOpenCheck,
    description: "First-year credit completion, then gateway course completion: trends over time, by student group.",
    tabs: [
      overviewTab("student-support", "Credit completion and gateway completion against the strategic-plan targets."),
      {
        slug: "credit-completion",
        label: "Credit completion",
        description: "First-year credit completion by cohort, first-time and transfer-in, compared by student group.",
        dashboard: "student-support-credit-completion",
      },
      {
        slug: "gateway-courses",
        label: "Gateway courses",
        description: "Gateway math and English completion in year 1, compared by student group.",
        dashboard: "student-support-gateway-courses",
      },
    ],
    readsChosenCollege: true,
    filters: pickFilters("cohortYear", "enrollmentType", "gender", "firstGeneration", "courseModality"),
    needs: "dashboards.student_support",
  },
  {
    id: "leadership",
    label: "Leadership",
    href: "/leadership",
    icon: Landmark,
    description: "Persistence, retention and completion at a glance",
    tabs: [
      overviewTab("leadership", "Progress to target and benchmarks, with persistence and retention trends."),
      {
        slug: "persistence-retention",
        label: "Persistence and retention",
        description: "Persistence (continuing anywhere) and retention (staying here) by cohort and student group.",
        dashboard: "leadership-persistence-retention",
      },
      {
        slug: "time-to-completion",
        label: "Time to completion",
        description: "How long completers took to earn a credential, and how that differs by student group.",
        dashboard: "leadership-time-to-completion",
      },
    ],
    readsChosenCollege: true,
    filters: pickFilters("cohortYear", "enrollmentType"),
    needs: "dashboards.leadership",
  },
  {
    id: "student-journey",
    label: "Student Journey",
    href: "/student-journey",
    icon: Route,
    readsChosenCollege: true,
    // The part that needs each college's own files: PDP joined with them, student by student. No description: its
    // tabs and the joined-sources strip on its Overview say what it is.
    // Its own group in the sidebar, each tab an item there. Which college data it connects, each college decides:
    // a view lists its college, and only the chosen college's views show. Tutoring is a worked example for all.
    tabsInSidebar: true,
    tabs: [
      {
        slug: "tutoring",
        label: "Tutoring",
        description: "Gateway completion for tutored and non-tutored students.",
        dashboard: "student-journey-tutoring",
      },
      {
        slug: "orientation",
        label: "Orientation experience",
        description: "Orientation ratings and their relationship to next-fall retention.",
        dashboard: "student-journey-orientation",
        colleges: ["EXAMPLE_A"],
      },
      {
        slug: "attendance",
        label: "Class attendance and grades",
        description: "Class attendance and its relationship to course pass rates.",
        dashboard: "student-journey-attendance",
        colleges: ["EXAMPLE_A"],
      },
      {
        slug: "activities",
        label: "Activities",
        description: "First-year activity participation and its relationship to retention.",
        dashboard: "student-journey-activities",
        colleges: ["EXAMPLE_B"],
      },
      {
        // Last: the college files joined so far, and how they connect to PDP. No description: the joined-sources
        // strip at its top says what it is.
        slug: "resources",
        label: "Resources & References",
      },
    ],
    // The college comes from the college selector in the top bar, not a filter.
    filters: pickFilters("cohortYear", "enrollmentType", "enrollmentIntensity", "firstGeneration"),
    needs: "dashboards.student",
  },
  {
    id: "askme",
    label: "Askme",
    href: "/askme",
    icon: MessageCircle,
    description: "Answers from saved Student Insights, using the latest data.",
    tabs: [
      { slug: "canvas", label: "Canvas", description: "Ask a question; its chart, takeaway and query appear here." },
      {
        slug: "top-insights",
        label: "Top Student Insights",
        description: "Questions analysts have answered, grouped by topic.",
      },
    ],
    filters: [],
    showsAskButton: true,
  },
  {
    // Askme's AI side: one switch, Askme with AI in AI Settings, opens all of it. What-If compares the same students as
    // Student Overview.
    id: "askme-with-ai",
    label: "Askme with AI",
    href: "/askme-with-ai",
    icon: Sparkles,
    description: "Ask in plain English, and explore what could change.",
    tabsInSidebar: true,
    tabs: [
      {
        slug: "analyst",
        label: "Askme Analyst",
        description: "Turn new questions into charts and Student Insight drafts.",
        icon: Sparkles,
        usesAi: true,
      },
      {
        slug: "what-if",
        label: "Askme What-If",
        description:
          "Pick an outcome and something your college can change. See the gap in your own students' data, what moving more students across it could mean, and, with Askme Planner, what it would take.",
        icon: SlidersHorizontal,
        needs: "dashboards.student",
        experimental: true,
      },
    ],
    filters: [],
    needs: "askme_with_ai",
  },
  {
    id: "analyst-workspace",
    label: "Analyst Workspace",
    href: "/analyst-workspace",
    icon: DatabaseZap,
    description: "Tools to bring data in, build with it, and query it directly.",
    tabsInSidebar: true,
    width: "72vw",
    // Build with the data, bring it in, then query it directly. The first tab is the page's root address. Askme Analyst
    // lives under Ask Your Data › Askme with AI.
    tabs: [
      {
        slug: "chart-studio",
        label: "Chart Studio",
        description: "Build a chart by dragging fields, from the latest data.",
        icon: ChartNoAxesCombined,
        needs: "workspace.query",
      },
      {
        slug: "insight-builder",
        label: "Student Insight Builder",
        description:
          "Turn a question people ask into a saved insight: its chart and takeaway, answered in Askme from the latest data.",
        icon: MessageCircleQuestionMark,
        needs: "insights.edit",
      },
      {
        slug: "data-uploads",
        label: "Data Uploads",
        description: "Add a college's own data, like tutoring. Student IDs are anonymized before the file is sent.",
        icon: Upload,
        tabLabel: "Upload a file",
        needs: "workspace.upload",
      },
      {
        slug: "how-uploads-work",
        label: "How uploads work",
        description:
          "What happens to a college's file, from its own computer to what analysts read, one row at a time.",
        under: "data-uploads",
        needs: "workspace.upload",
      },
      {
        slug: "sql-playground",
        label: "SQL Playground",
        // Querying the data directly, apart from building with it.
        startsGroup: true,
        description: "A read-only SQL worksheet over the data, with a top-line summary of the rows.",
        icon: SquareTerminal,
        needs: "workspace.query",
      },
      {
        slug: "table-explorer",
        label: "Data Table Explorer",
        description:
          "Every table an analyst can read, page by page. Hidden columns show no values, and names and emails are masked.",
        icon: Table2,
        needs: "workspace.query",
      },
    ],
    filters: [],
  },
  {
    id: "command-center",
    label: "Command Center",
    href: "/command-center",
    icon: UserCog,
    description: "Where SuperAdmins decide who can do what.",
    tabsInSidebar: true,
    width: "80vw",
    tabs: [
      {
        slug: "roles-and-access",
        label: "Roles & Access",
        description: "What each role can use. A person can use whatever any of their roles allows.",
        icon: ShieldCheck,
      },
      {
        slug: "ai-settings",
        label: "AI Settings",
        description:
          "Turn AI on or off for the whole college, choose its allowed models, and decide who has each AI feature.",
        icon: BotMessageSquare,
      },
      {
        slug: "people-directory",
        label: "People Directory",
        description:
          "Everyone at the college: find them, see when they were last active, change their name, email and roles, send a reset link, and deactivate or reactivate them.",
        icon: BookUser,
      },
      {
        slug: "people",
        label: "People",
        description: "Invite people, and follow the invite and reset links that are still open.",
        icon: UserPlus,
      },
      {
        slug: "usage-and-activity",
        label: "Usage & Activity",
        description: "Activity, active share links, and unanswered questions.",
        icon: Activity,
      },
    ],
    filters: [],
    needs: "command_center",
  },
];

export function isSectionId(value: string): value is SectionId {
  return sections.some((section) => section.id === value);
}

export function getSectionById(id: SectionId): Section {
  const section = sections.find((candidate) => candidate.id === id);
  if (!section) throw new Error(`Unknown section: ${id}`);
  return section;
}

/**
 * The app's five groups, in order. The sidebar and Home's start page both read this one list, so they can't drift.
 * A group with no sections yet still shows, marked "Coming soon", with its description saying what's coming. In the
 * sidebar, a group none of whose pages the person can open doesn't show (lib/access.ts).
 */
/** `description`: one line under the group's name on Home, only where it adds something the name doesn't. */
export type SectionGroup = { id: string; label: string; icon: LucideIcon; description?: string; sections: Section[] };

export const sectionGroups: SectionGroup[] = (
  [
    {
      id: "dashboards-and-metrics",
      label: "Dashboards & Metrics",
      icon: ChartColumn,
      ids: ["student-profile", "student-support", "leadership"],
    },
    {
      id: "student-journey",
      label: "Student Journey",
      icon: Route,
      description: "Your college's own records and surveys, connected to PDP.",
      ids: ["student-journey"],
    },
    {
      id: "ask-your-data",
      label: "Ask Your Data",
      icon: MessagesSquare,
      description: "Questions about your data, answered with a chart and a short takeaway.",
      ids: ["askme", "askme-with-ai"],
    },
    {
      id: "analyst-workspace",
      label: "Analyst Workspace",
      icon: DatabaseZap,
      ids: ["analyst-workspace"],
    },
    {
      id: "command-center",
      label: "Command Center",
      icon: UserCog,
      description: "Who can do what: people, roles and access, AI settings, and usage.",
      ids: ["command-center"],
    },
  ] satisfies (Omit<SectionGroup, "sections"> & { ids: SectionId[] })[]
).map(({ ids, ...group }) => ({ ...group, sections: ids.map(getSectionById) }));
