/**
 * What the signed-in person can open, from GET /me: the permissions their roles give and the AI features given to
 * them. The sidebar shows only what they can open, a page they can't open says so, and each person starts on
 * a page of their own (`startPage`). This only shows and hides; refusing requests is the server's job.
 */

import { getSectionById, type Section, type SectionGroup, type SectionTab, sectionGroups } from "@/content/sections";
import type { CollegeCode } from "@/content/colleges";
import { getPageLinks, type PageLink, sectionTabHref } from "@/lib/sections";
import type { Me, Permission } from "@/services/auth";
import { type AiFeature, aiFeatures, type Role } from "@/services/command-center";

/** What a section or tab needs: a permission from the person's roles, or an AI feature given to them (GET /me's ai_features). */
export type Need = Permission | AiFeature;

export type Access = { permissions: ReadonlySet<Permission>; aiFeatures: ReadonlySet<AiFeature> };

export function accessFor(me: Pick<Me, "permissions" | "ai_features">): Access {
  return { permissions: new Set(me.permissions), aiFeatures: new Set(me.ai_features) };
}

function isAiFeature(need: Need): need is AiFeature {
  return (aiFeatures as readonly string[]).includes(need);
}

/** Whether they meet a need. Nothing needed is anyone signed in's; with nobody known (null), only that. */
export function meets(need: Need | undefined, access: Access | null): boolean {
  if (need === undefined) return true;
  if (access === null) return false;
  return isAiFeature(need) ? access.aiFeatures.has(need) : access.permissions.has(need);
}

/** Whether they can open a tab: they have what its section and the tab itself need. */
export function canOpenTab(section: Section, tab: SectionTab, access: Access | null): boolean {
  return meets(section.needs, access) && meets(tab.needs, access);
}

/** Whether they can open a page link: a tool's tab, or a section's link, which opens its first tab. */
function canOpenPage(link: PageLink, access: Access | null): boolean {
  return canOpenTab(link.section, link.tool ?? link.section.tabs[0], access);
}

/** A section's pages for the chosen college that they can open: its links in the sidebar. */
export function openPageLinks(
  section: Section,
  college: CollegeCode | null | undefined,
  access: Access | null,
): PageLink[] {
  return getPageLinks(section, college).filter((link) => canOpenPage(link, access));
}

/**
 * Whether a group shows: it has a page they can open, or no sections yet ("Coming soon"). A group whose pages are
 * all closed to them doesn't show at all.
 */
export function showsGroup(
  group: SectionGroup,
  college: CollegeCode | null | undefined,
  access: Access | null,
): boolean {
  return (
    group.sections.length === 0 || group.sections.some((section) => openPageLinks(section, college, access).length > 0)
  );
}

/**
 * Where someone with just this one role starts, best first: their own dashboard, or an analyst's Askme Analyst, and
 * the Student Insight Builder when Askme Analyst was taken from them.
 */
const ROLE_START_PAGES: Record<Exclude<Role, "SuperAdmin">, () => string[]> = {
  StudentSupport: () => [getSectionById("student-support").href],
  Leadership: () => [getSectionById("leadership").href],
  Analyst: () => [sectionTabHref("askme-with-ai", "analyst"), sectionTabHref("analyst-workspace", "insight-builder")],
};

/**
 * Where someone starts after signing in, and where Home takes them: with one role, that role's page; a SuperAdmin, or
 * someone with several roles, Student Overview. One they can't open gives way to the first page they can, so nobody
 * starts on "you can't open this".
 */
export function startPage(
  me: Pick<Me, "roles" | "permissions" | "ai_features"> | null,
  college: CollegeCode | null,
): string {
  const [only, ...others] = me?.roles ?? [];
  const wanted =
    only && only !== "SuperAdmin" && others.length === 0
      ? ROLE_START_PAGES[only]()
      : [getSectionById("student-profile").href];
  const access = me && accessFor(me);
  const open = sectionGroups.flatMap((group) =>
    group.sections.flatMap((section) => openPageLinks(section, college, access)),
  );
  return wanted.find((href) => open.some((link) => link.href === href)) ?? open[0]?.href ?? wanted[0];
}
