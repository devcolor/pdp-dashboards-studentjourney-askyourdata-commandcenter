import { apiRequest } from "@/lib/api-client";
import type { Dashboard, DashboardName } from "@/lib/dashboards";

export const sharedPagesPath = "/shared-pages";
export const sharedPageRevokePath = `${sharedPagesPath}/{shared_page_id}/revoke`;

export type SharedPageCreate = {
  /** The page as the app names it, e.g. "Leadership". */
  page: string;
  dashboards: DashboardName[];
  /** The page's filters, as its dashboards' query takes them. */
  filters: Record<string, string>;
};

/** A shared page as its link opens it. Times are ISO strings. */
export type SharedPage = {
  page: string;
  college: string | null;
  /** The filters it was made with, stored with it. Unset ones are null; first_generation can be a boolean. */
  filters: Record<string, string | number | boolean | null>;
  as_of: string;
  data_updated_at: string | null;
  expires_at: string;
  /** Groups of this many students or fewer are left out: no value, no count. */
  hidden_group_size: number;
  /** The rule, as the page states it, e.g. "Groups of 10 or fewer students are left out." */
  privacy_rule: string;
  tabs: { label: string; dashboard: Dashboard }[];
};

/** Freezes the page's tabs on the server and returns the link's token. */
export function createSharedPage(body: SharedPageCreate): Promise<{ token: string; expires_at: string }> {
  return apiRequest(sharedPagesPath, { method: "POST", json: body });
}

export function fetchSharedPage(token: string): Promise<SharedPage> {
  return apiRequest<SharedPage>(`${sharedPagesPath}/${encodeURIComponent(token)}`, { cache: "no-store" });
}

/** Stops a link working at once, by its id (Command Center › Usage & Activity lists them), never its token. */
export function revokeSharedPage(id: string): Promise<void> {
  return apiRequest<void>(sharedPageRevokePath.replace("{shared_page_id}", encodeURIComponent(id)), { method: "POST" });
}
