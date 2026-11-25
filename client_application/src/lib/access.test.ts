import { describe, expect, test } from "bun:test";

import { getSectionById, sectionGroups, sections } from "@/content/sections";
import { type Access, canOpenTab, meets, openPageLinks, showsGroup, startPage } from "@/lib/access";
import type { Permission } from "@/services/auth";
import type { AiFeature } from "@/services/command-center";

const EVERY_PERMISSION: Permission[] = [
  "dashboards.student",
  "dashboards.student_support",
  "dashboards.leadership",
  "share.create",
  "workspace.query",
  "workspace.upload",
  "insights.edit",
  "command_center",
];

/** Each role's permissions, as ROLE_PERMISSIONS in server_application/app/core/access.py gives them. */
const ROLE_PERMISSIONS = {
  StudentSupport: ["dashboards.student", "dashboards.student_support", "share.create"],
  Leadership: ["dashboards.student", "dashboards.leadership", "share.create"],
  Analyst: EVERY_PERMISSION.filter((permission) => permission !== "command_center"),
  SuperAdmin: EVERY_PERMISSION,
} satisfies Record<string, Permission[]>;

/** Analysts and SuperAdmins have Askme with AI by default; `withAi` gives it to anyone else, or takes it. */
function signedInAs(role: keyof typeof ROLE_PERMISSIONS, { withAi }: { withAi?: boolean } = {}): Access {
  const hasAi = withAi ?? (ROLE_PERMISSIONS[role] as Permission[]).includes("insights.edit");
  const aiFeatures: AiFeature[] = hasAi ? ["askme_with_ai"] : [];
  return { permissions: new Set(ROLE_PERMISSIONS[role]), aiFeatures: new Set(aiFeatures) };
}

/** The groups and pages the sidebar shows them, by id, with Example College B chosen. */
function shownTo(access: Access | null): [string, string[]][] {
  return sectionGroups
    .filter((group) => showsGroup(group, "EXAMPLE_B", access))
    .map((group) => [
      group.id,
      group.sections.flatMap((section) => openPageLinks(section, "EXAMPLE_B", access)).map((link) => link.id),
    ]);
}

const STUDENT_JOURNEY: [string, string[]] = [
  "student-journey",
  ["student-journey/tutoring", "student-journey/activities", "student-journey/resources"],
];
const ANALYST_WORKSPACE: [string, string[]] = [
  "analyst-workspace",
  [
    "analyst-workspace/chart-studio",
    "analyst-workspace/insight-builder",
    "analyst-workspace/data-uploads",
    "analyst-workspace/sql-playground",
    "analyst-workspace/table-explorer",
  ],
];
const COMMAND_CENTER: [string, string[]] = [
  "command-center",
  [
    "command-center/roles-and-access",
    "command-center/ai-settings",
    "command-center/people-directory",
    "command-center/people",
    "command-center/usage-and-activity",
  ],
];

describe("each person sees only their parts (the plan's table)", () => {
  test("StudentSupport: Student Overview, StudentSupport, Student Journey and Askme", () => {
    expect(shownTo(signedInAs("StudentSupport"))).toEqual([
      ["dashboards-and-metrics", ["student-profile", "student-support"]],
      STUDENT_JOURNEY,
      ["ask-your-data", ["askme"]],
    ]);
  });

  test("Leadership: Student Overview, Leadership, Student Journey and Askme", () => {
    expect(shownTo(signedInAs("Leadership"))).toEqual([
      ["dashboards-and-metrics", ["student-profile", "leadership"]],
      STUDENT_JOURNEY,
      ["ask-your-data", ["askme"]],
    ]);
  });

  test("Analyst: all four dashboard sections, Askme, Askme with AI and the Analyst Workspace", () => {
    expect(shownTo(signedInAs("Analyst"))).toEqual([
      ["dashboards-and-metrics", ["student-profile", "student-support", "leadership"]],
      STUDENT_JOURNEY,
      ["ask-your-data", ["askme", "askme-with-ai/analyst", "askme-with-ai/what-if"]],
      ANALYST_WORKSPACE,
    ]);
  });

  test("SuperAdmin: everything, Command Center too", () => {
    expect(shownTo(signedInAs("SuperAdmin"))).toEqual([
      ["dashboards-and-metrics", ["student-profile", "student-support", "leadership"]],
      STUDENT_JOURNEY,
      ["ask-your-data", ["askme", "askme-with-ai/analyst", "askme-with-ai/what-if"]],
      ANALYST_WORKSPACE,
      COMMAND_CENTER,
    ]);
  });

  test("Askme with AI opens its pages, whatever their roles", () => {
    const givenIt: [string, string[]] = ["ask-your-data", ["askme", "askme-with-ai/analyst", "askme-with-ai/what-if"]];
    expect(shownTo(signedInAs("StudentSupport", { withAi: true }))).toContainEqual(givenIt);
    expect(shownTo(signedInAs("StudentSupport"))).toContainEqual(["ask-your-data", ["askme"]]);
    expect(shownTo(signedInAs("SuperAdmin"))).toContainEqual([
      "ask-your-data",
      ["askme", "askme-with-ai/analyst", "askme-with-ai/what-if"],
    ]);
  });

  test("Askme with AI shows only for those given it", () => {
    const shown = shownTo(signedInAs("Analyst", { withAi: false }));
    expect(shown).toContainEqual(["ask-your-data", ["askme"]]);
    expect(shown.flatMap(([, pages]) => pages)).not.toContain("askme-with-ai/analyst");
  });

  test("with nobody known, only Askme", () => {
    expect(shownTo(null)).toEqual([["ask-your-data", ["askme"]]]);
  });
});

describe("a page opened by its address", () => {
  const leadership = getSectionById("leadership");
  const workspace = getSectionById("analyst-workspace");
  const tabOf = (section: typeof workspace, slug: string) => section.tabs.find((tab) => tab.slug === slug)!;

  test("StudentSupport opens none of Leadership's tabs", () => {
    expect(leadership.tabs.map((tab) => canOpenTab(leadership, tab, signedInAs("StudentSupport")))).toEqual(
      leadership.tabs.map(() => false),
    );
    expect(canOpenTab(leadership, leadership.tabs[1], signedInAs("Leadership"))).toBe(true);
  });

  test("a tool's own tab needs what the tool needs: How uploads work is for those who upload", () => {
    const howUploadsWork = tabOf(workspace, "how-uploads-work");
    expect(canOpenTab(workspace, howUploadsWork, signedInAs("Leadership"))).toBe(false);
    expect(canOpenTab(workspace, howUploadsWork, signedInAs("Analyst"))).toBe(true);
  });

  test("an Analyst doesn't open Command Center", () => {
    const commandCenter = getSectionById("command-center");
    expect(canOpenTab(commandCenter, commandCenter.tabs[0], signedInAs("Analyst"))).toBe(false);
    expect(canOpenTab(commandCenter, commandCenter.tabs[0], signedInAs("SuperAdmin"))).toBe(true);
  });

  test("only Ask is for anyone signed in: every other section, and every Analyst Workspace tool, names its need", () => {
    const openToEveryone = sections.filter((section) => section.tabs.some((tab) => canOpenTab(section, tab, null)));
    expect(openToEveryone.map((section) => section.id)).toEqual(["askme"]);
  });
});

describe("meets", () => {
  const access: Access = {
    permissions: new Set(["workspace.query"]),
    aiFeatures: new Set(["askme_with_ai"]),
  };

  test("nothing needed is met by anyone, even before it's known who's signed in", () => {
    expect(meets(undefined, access)).toBe(true);
    expect(meets(undefined, null)).toBe(true);
  });

  test("a permission is met by having it, and by no one before it's known", () => {
    expect(meets("workspace.query", access)).toBe(true);
    expect(meets("workspace.upload", access)).toBe(false);
    expect(meets("workspace.query", null)).toBe(false);
  });

  test("an AI feature is met by being given it", () => {
    expect(meets("askme_with_ai", access)).toBe(true);
    expect(meets("askme_with_ai", { ...access, aiFeatures: new Set() })).toBe(false);
  });
});

describe("startPage", () => {
  type RoleName = keyof typeof ROLE_PERMISSIONS;
  const me = (...roles: RoleName[]) => ({
    roles,
    permissions: [...new Set(roles.flatMap((role) => ROLE_PERMISSIONS[role]))],
    ai_features: roles.some((role) => role === "Analyst" || role === "SuperAdmin") ? ["askme_with_ai" as const] : [],
  });

  test("one role starts on that role's page", () => {
    expect(startPage(me("StudentSupport"), "EXAMPLE_A")).toBe("/student-support");
    expect(startPage(me("Leadership"), "EXAMPLE_A")).toBe("/leadership");
    expect(startPage(me("Analyst"), "EXAMPLE_A")).toBe("/askme-with-ai");
  });

  test("a SuperAdmin, or someone with several roles, starts on Student Overview", () => {
    expect(startPage(me("SuperAdmin"), "EXAMPLE_A")).toBe("/student-profile");
    expect(startPage(me("Leadership", "Analyst"), "EXAMPLE_A")).toBe("/student-profile");
  });

  test("an Analyst without Askme Analyst starts on the Student Insight Builder", () => {
    expect(startPage({ ...me("Analyst"), ai_features: [] }, "EXAMPLE_A")).toBe("/analyst-workspace/insight-builder");
  });

  test("a start page they can't open gives way to the first one they can", () => {
    const noDashboards = {
      roles: ["Leadership", "Analyst"] as RoleName[],
      permissions: [],
      ai_features: [],
    };
    expect(startPage(noDashboards, "EXAMPLE_A")).toBe("/askme");
    expect(startPage(null, "EXAMPLE_A")).toBe("/askme");
  });
});
