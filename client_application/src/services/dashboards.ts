import { apiRequest } from "@/lib/api-client";
import type { Dashboard, DashboardName } from "@/lib/dashboards";
import { toQuerySuffix } from "@/lib/filters";

export const filterOptionsPath = "/dashboards/filter-options";

export function dashboardPath(name: DashboardName): string {
  return `/dashboards/${name}`;
}

/** What each filter can be set to at one college, e.g. { gender: ["Female", "Male"] }. */
export function fetchFilterOptions(organization: string): Promise<Record<string, string[]>> {
  return apiRequest<Record<string, string[]>>(`${filterOptionsPath}?organization=${organization}`, {
    cache: "no-store",
  });
}

/** One dashboard, counting only the students that match the filters in `query` (e.g. "gender=Female"). */
export function fetchDashboard(name: DashboardName, query: string): Promise<Dashboard> {
  return apiRequest<Dashboard>(`${dashboardPath(name)}${toQuerySuffix(query)}`, { cache: "no-store" });
}
