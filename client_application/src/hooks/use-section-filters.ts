"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

import type { Section } from "@/content/sections";
import { useChosenCollege } from "@/hooks/use-college";
import {
  ALL_FILTER_VALUE,
  buildFilterQuery,
  buildQueryWithFilterValues,
  type FilterValues,
  getActiveFilters,
  getFilterValues,
  toQuerySuffix,
  toUrlFilterValues,
  withCollegeQuery,
} from "@/lib/filters";

/**
 * A section's applied filters, read from the URL, and the ways to change them. Switching tabs keeps the query,
 * so filters carry over. A section that reads the college from the college selector gets it as `organization`
 * in its API query; until that college is known, `isReady` is false and nothing should fetch.
 */
export function useSectionFilters(section: Pick<Section, "filters" | "readsChosenCollege">) {
  const { filters } = section;
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const chosenCollege = useChosenCollege();
  const college = section.readsChosenCollege ? chosenCollege : undefined;

  function applyFilterValues(values: FilterValues) {
    const query = buildQueryWithFilterValues(new URLSearchParams(searchParams), toUrlFilterValues(filters, values));
    router.replace(`${pathname}${toQuerySuffix(query)}`, { scroll: false });
  }

  const filterQuery = buildFilterQuery(filters, searchParams);
  const filterValues = getFilterValues(filters, searchParams);
  return {
    /** False only while a section that reads the chosen college is waiting for the browser's remembered choice. */
    isReady: college !== null,
    /** The college chosen in the college selector, for a section that reads it; otherwise undefined. */
    college,
    activeFilters: getActiveFilters(filters, searchParams),
    appliedFilterValues: filterValues,
    /** Only this section's filters and required choices, as the API takes them. */
    appliedFilterQuery: college ? withCollegeQuery(filterQuery, college) : filterQuery,
    applyFilterValues,
    removeFilter: (key: string) => applyFilterValues({ [key]: ALL_FILTER_VALUE }),
    clearFilters: () => applyFilterValues(Object.fromEntries(filters.map((filter) => [filter.key, ALL_FILTER_VALUE]))),
  };
}
