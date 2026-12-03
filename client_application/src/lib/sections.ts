/** Where each section and tab lives, which one an address belongs to, and the breadcrumb for it. */

import type { LucideIcon } from "lucide-react";

import type { TabBarItem } from "@/lib/navigation-items";
import { sandboxExamples } from "@/content/sandbox-examples";
import { type CollegeCode, getCollege } from "@/content/colleges";
import { getSectionById, type Section, type SectionId, type SectionTab, sections } from "@/content/sections";
import { routes } from "@/lib/routes";

/** The first tab lives at the section root (/leadership), the rest under it (/leadership/credits-year-one). */
function getSectionTabHref(section: Section, tab: SectionTab, query = ""): string {
  const path = section.tabs[0].slug === tab.slug ? section.href : `${section.href}/${tab.slug}`;
  return `${path}${query}`;
}

function findSectionTab(section: Section, slug: string): SectionTab | undefined {
  return section.tabs.find((tab) => tab.slug === slug);
}

/** A tab's address, wherever it sits in its section: links stay right when the tabs are reordered. */
export function sectionTabHref(sectionId: SectionId, slug: string): string {
  const section = getSectionById(sectionId);
  const tab = findSectionTab(section, slug);
  if (!tab) throw new Error(`${sectionId} has no tab "${slug}".`);
  return getSectionTabHref(section, tab);
}

/**
 * Whether a tab shows the strip saying PDP joins the college's own files: only Student Journey's Overview, the
 * page that introduces that join. Its other tabs go straight to their view.
 */
export function showsJoinedSources(sectionId: SectionId, slug: string): boolean {
  return sectionId === "student-journey" && slug === "resources";
}

/**
 * Whether a tools section's pages show a chip per tool above the title. Student Journey doesn't: its items are
 * already in the left pane, and the chips only repeated them. Analyst Workspace and Command Center do.
 */
export function showsToolChips(sectionId: SectionId): boolean {
  return sectionId !== "student-journey";
}

/** Whether a page says "Experimental": its whole section is, or its tool is. */
export function isExperimental(section: Section, tab: SectionTab): boolean {
  return Boolean(section.experimental || toolTab(section, tab).experimental);
}

/** The tool a tab belongs to: the tab it sits `under`, or itself. */
export function toolTab(section: Section, tab: SectionTab): SectionTab {
  return (tab.under && findSectionTab(section, tab.under)) || tab;
}

/** A page's link in the sidebar. */
export type PageLink = {
  id: string;
  href: string;
  label: string;
  icon: LucideIcon;
  /** One line on what it's for: the tool's or the section's description, if it has one. */
  line?: string;
  section: Section;
  /** Set for a tool: the tab it opens. */
  tool?: SectionTab;
};

/** Whether a tab is for this college: tabs that name no college are for every college. */
function isTabForCollege(tab: SectionTab, college: CollegeCode | null | undefined): boolean {
  return !tab.colleges || (college != null && tab.colleges.includes(college));
}

/** A section's tabs for the college chosen in the college selector; with none known yet, those for every college. */
export function tabsForCollege(section: Section, college: CollegeCode | null | undefined): SectionTab[] {
  return section.tabs.filter((tab) => isTabForCollege(tab, college));
}

/**
 * What a tab opened by its address does at this college: it shows only for its own colleges. For another college
 * it never shows, not even by switching; the page names whose view it is.
 */
export type TabAtCollege = { status: "show" } | { status: "other-colleges"; collegeNames: string[] };

export function tabAtCollege(tab: SectionTab, college: CollegeCode): TabAtCollege {
  if (isTabForCollege(tab, college)) return { status: "show" };
  return { status: "other-colleges", collegeNames: (tab.colleges ?? []).map((code) => getCollege(code).name) };
}

/**
 * A section's pages: one per tool in a tools section (Analyst Workspace, Student Journey), otherwise the section
 * itself. Only the tabs for `college`, the one chosen in the college selector.
 */
export function getPageLinks(section: Section, college?: CollegeCode | null): PageLink[] {
  if (!section.tabsInSidebar) {
    return [
      {
        id: section.id,
        href: section.href,
        label: section.label,
        icon: section.icon,
        line: section.description,
        section,
      },
    ];
  }
  return tabsForCollege(section, college)
    .filter((tab) => !tab.under)
    .map((tab) => ({
      id: `${section.id}/${tab.slug}`,
      href: getSectionTabHref(section, tab),
      label: tab.label,
      icon: tab.icon ?? section.icon,
      line: tab.description,
      section,
      tool: tab,
    }));
}

/**
 * Whether following a page link from the page at `pathname` keeps the filters in the address: moving to another
 * page of the same section does, as its tab bar does; any other link starts fresh.
 */
export function pageLinkKeepsFilters(link: PageLink, pathname: string): boolean {
  return findSectionForPath(pathname)?.id === link.section.id && link.section.filters.length > 0;
}

/** Whether a page link is the page at this address, or a tab of its tool (Data Uploads › How uploads work). */
export function isPageLinkActive(link: PageLink, pathname: string): boolean {
  if (findSectionForPath(pathname)?.id !== link.section.id) return false;
  if (!link.tool) return true;
  const activeTab = getActiveSectionTab(link.section, pathname);
  return activeTab !== undefined && toolTab(link.section, activeTab).slug === link.tool.slug;
}

/** The section an address is in, e.g. /leadership/credits-year-one is in Leadership. */
export function findSectionForPath(pathname: string): Section | undefined {
  return sections.find((section) => pathname === section.href || pathname.startsWith(`${section.href}/`));
}

/** The tab an address shows: its slug after the section, or the first tab at the section root. */
export function getActiveSectionTab(section: Section, pathname: string): SectionTab | undefined {
  const slug = pathname.slice(section.href.length + 1).split("/")[0];
  return slug ? findSectionTab(section, slug) : section.tabs[0];
}

type SectionTabResolution =
  { status: "found"; tab: SectionTab } | { status: "redirect-to-section-root" } | { status: "not-found" };

/**
 * What a section's [[...tab]] address shows. No segment is the first tab; the first tab's own slug redirects to
 * the section root, so each tab has one address; anything else unknown is a 404.
 */
export function resolveSectionTab(section: Section, segments: string[] | undefined): SectionTabResolution {
  if (!segments || segments.length === 0) return { status: "found", tab: section.tabs[0] };
  if (segments.length > 1) return { status: "not-found" };

  const tab = findSectionTab(section, segments[0]);
  if (!tab) return { status: "not-found" };
  if (tab.slug === section.tabs[0].slug) return { status: "redirect-to-section-root" };
  return { status: "found", tab };
}

/** Every tab address of a section, for its [[...tab]] page to build ahead of time. */
export function getSectionTabStaticParams(section: Section): { tab: string[] }[] {
  return [{ tab: [] }, ...section.tabs.slice(1).map((tab) => ({ tab: [tab.slug] }))];
}

type Breadcrumb = { label: string; href?: string };

/**
 * Home › Leadership › Credits earned year 1, or for a tool's own tab, Home › Analyst Workspace › Data Uploads ›
 * How uploads work. The last crumb is the current page, so it has no link.
 */
export function getBreadcrumbsForPath(pathname: string): Breadcrumb[] {
  // "Home", not the app's name, so the way back is obvious.
  const home: Breadcrumb = { label: "Home", href: routes.landing };
  if (pathname === routes.sandbox || pathname.startsWith(`${routes.sandbox}/`))
    return getSandboxBreadcrumbs(home, pathname);

  const section = findSectionForPath(pathname);
  if (!section) return [{ label: home.label }];

  const tab = getActiveSectionTab(section, pathname);
  if (!tab || section.tabs.length < 2) return [home, { label: section.label }];
  const sectionCrumb = { label: section.label, href: section.href };
  const tool = toolTab(section, tab);
  if (tool === tab) return [home, sectionCrumb, { label: tab.label }];
  return [home, sectionCrumb, { label: tool.label, href: getSectionTabHref(section, tool) }, { label: tab.label }];
}

/** Home › Sandbox › Knowledge Library, and › Askme What-If · How to use on a page under it. */
function getSandboxBreadcrumbs(home: Breadcrumb, pathname: string): Breadcrumb[] {
  const sandbox = { label: "Sandbox", href: routes.sandbox };
  for (const example of sandboxExamples) {
    if (example.href === pathname) return [home, sandbox, { label: example.label }];
    const page = example.pages?.find((candidate) => candidate.href === pathname);
    if (page) return [home, sandbox, { label: example.label, href: example.href }, { label: page.label }];
  }
  return [home, { label: "Sandbox" }];
}

/**
 * The section's tabs for the tab bar, those for `college` only. Each link keeps `querySuffix`, so filters carry over.
 * In a tools section, only the open tool's own tabs: the tools themselves are links in the sidebar.
 */
export function buildSectionTabBarItems(
  section: Section,
  pathname: string,
  querySuffix: string,
  college?: CollegeCode | null,
): TabBarItem[] {
  const activeTab = getActiveSectionTab(section, pathname);
  const tool = section.tabsInSidebar && activeTab ? toolTab(section, activeTab) : undefined;
  if (section.tabsInSidebar && !tool) return [];
  const forCollege = tabsForCollege(section, college);
  const tabs = tool ? forCollege.filter((tab) => tab === tool || tab.under === tool.slug) : forCollege;
  return tabs.map((tab) => ({
    id: tab.slug,
    label: tab.tabLabel ?? tab.label,
    href: getSectionTabHref(section, tab, querySuffix),
    isActive: activeTab?.slug === tab.slug,
  }));
}
