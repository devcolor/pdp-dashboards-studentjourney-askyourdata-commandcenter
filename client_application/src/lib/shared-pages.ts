/**
 * Sharing a dashboard page: a snapshot of the tabs someone picks, with their numbers frozen on the day it's shared,
 * like a balance sheet, so figures quoted from it tie out to "As of" a date. The server builds and keeps it
 * (services/shared-pages.ts); it holds only what the page showed, never student rows, so "anyone with the link" is
 * safe. Its link stops working when it expires.
 */

import { getCollege, isCollegeCode } from "@/content/colleges";
import { brand } from "@/content/brand";
import { type Section, type SectionTab, sections } from "@/content/sections";
import type { Dashboard, DashboardName } from "@/lib/dashboards";
import type { FilterValues } from "@/lib/filters";
import { fetchDashboard } from "@/services/dashboards";
import type { SharedPage } from "@/services/shared-pages";

type ShareableTab = SectionTab & { dashboard: DashboardName };

/** What the report shows, whether it's a preview or opened from a link. */
export type ReportSnapshot = {
  title: string;
  college: string | null;
  /** When the numbers were taken: the "As of" date. */
  asOf: string;
  dataUpdatedAt: string | null;
  /** Known once shared: the rule the server applied to small groups, as the page states it. */
  privacyRule: string | null;
  /** The filters it was made with, as the API's keys and values: e.g. { cohort_year: "2023", gender: "Female" }. */
  filters: FilterValues;
  tabs: { label: string; description?: string; dashboard: Dashboard }[];
};

/** A section's tabs that can be shared: the ones drawn from a dashboard. */
export function shareableTabs(section: Section): ShareableTab[] {
  return section.tabs.filter((tab): tab is ShareableTab => Boolean(tab.dashboard));
}

/** Sections with at least one dashboard tab get a Share button. */
export function isShareable(section: Section): boolean {
  return shareableTabs(section).length > 0;
}

/**
 * The college a page shows, by its full name as the shared page shows it: a partner college's name from brand.ts,
 * otherwise the college list's label (MockCollege).
 */
export function collegeName(organization: string | undefined): string | null {
  if (!organization) return null;
  const partner = brand.credits.colleges.find((college) => college.code === organization);
  const known = isCollegeCode(organization) ? getCollege(organization).label : undefined;
  return partner?.name ?? known ?? null;
}

/** A tab's description, looked up by its dashboard, for a snapshot that only names the dashboard. */
function describeDashboard(name: DashboardName): string | undefined {
  return sections.flatMap(shareableTabs).find((tab) => tab.dashboard === name)?.description;
}

/** The picked tabs as they look now, for Preview. Saves nothing. */
export async function buildPreview(
  section: Section,
  tabs: ShareableTab[],
  filterQuery: string,
  college: string | null,
): Promise<ReportSnapshot> {
  const dashboards = await Promise.all(tabs.map((tab) => fetchDashboard(tab.dashboard, filterQuery)));
  return {
    title: section.label,
    college,
    asOf: new Date().toISOString(),
    dataUpdatedAt: null,
    privacyRule: null,
    filters: Object.fromEntries(new URLSearchParams(filterQuery)),
    tabs: tabs.map((tab, index) => ({ label: tab.label, description: tab.description, dashboard: dashboards[index] })),
  };
}

/** A shared page from its link, as the report shows it. */
export function toReportSnapshot(shared: SharedPage): ReportSnapshot {
  return {
    title: shared.page,
    college: shared.college,
    asOf: shared.as_of,
    dataUpdatedAt: shared.data_updated_at,
    privacyRule: shared.privacy_rule,
    // The stored filters, never the viewer's URL: the page names what it was made with.
    filters: Object.fromEntries(
      Object.entries(shared.filters).flatMap(([key, value]) => (value === null ? [] : [[key, String(value)]])),
    ),
    tabs: shared.tabs.map((tab) => ({ ...tab, description: describeDashboard(tab.dashboard.name) })),
  };
}

/** Where a shared page opens. With `print`, it opens the print dialog to save it as a PDF. */
export function sharedPagePath(token: string, { print = false } = {}): string {
  return `/share/${token}${print ? "?print=1" : ""}`;
}

/** "November 6, 2026": the date the figures tie out to. */
export function formatAsOf(at: string): string {
  return new Date(at).toLocaleDateString("en-US", { dateStyle: "long" });
}
