"use client";

import { useCallback } from "react";

import { getSectionById, type SectionId } from "@/content/sections";
import { useApiResource } from "@/hooks/use-api-resource";
import { useSectionFilters } from "@/hooks/use-section-filters";
import type { DashboardName } from "@/lib/dashboards";
import { fetchDashboard } from "@/services/dashboards";

/** A dashboard from the API, for the section's applied filters. Loads again whenever they change. */
export function useDashboard(dashboardName: DashboardName, sectionId: SectionId) {
  const { appliedFilterQuery, isReady } = useSectionFilters(getSectionById(sectionId));
  // Until the chosen college is known, wait rather than ask for no college, which would combine them.
  const loadDashboard = useCallback(
    () => (isReady ? fetchDashboard(dashboardName, appliedFilterQuery) : new Promise<never>(() => {})),
    [dashboardName, appliedFilterQuery, isReady],
  );
  const { resource, retry } = useApiResource(loadDashboard);
  return { resource, retry };
}
