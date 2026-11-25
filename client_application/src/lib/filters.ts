/**
 * Section filters live in the URL (?cohort_year=2025&gender=Female), so a filtered view can be bookmarked or
 * shared and survives a refresh. "All" is the absence of a key. The keys and values are the API's own.
 */

import { allSectionFilters, type FilterOption, type SectionFilter } from "@/content/sections";

export const ALL_FILTER_VALUE = "all";

export type ActiveFilter = { filter: SectionFilter; option: FilterOption };

/** One value per filter key, "all" included, e.g. { gender: "Female", cohort_year: "all" }. */
export type FilterValues = Record<string, string>;

type ReadableSearchParams = Pick<URLSearchParams, "get">;

/** A required choice, such as Organization: it has a default and no "All". */
function isRequiredChoice(filter: SectionFilter): boolean {
  return filter.defaultValue !== undefined;
}

/** The value the URL sets for a filter, if it's one of its options. */
function findSelectedOption(filter: SectionFilter, searchParams: ReadableSearchParams): FilterOption | undefined {
  return filter.options.find((candidate) => candidate.value === searchParams.get(filter.key));
}

/** The filters set in the URL that match a known option; unknown values and required choices are left out. */
export function getActiveFilters(filters: SectionFilter[], searchParams: ReadableSearchParams): ActiveFilter[] {
  return filters
    .filter((filter) => !isRequiredChoice(filter))
    .flatMap((filter) => {
      const option = findSelectedOption(filter, searchParams);
      return option ? [{ filter, option }] : [];
    });
}

/** The value a filter takes when the URL doesn't set one: "all", or a required choice's default. */
function getUnsetValue(filter: SectionFilter): string {
  return filter.defaultValue ?? ALL_FILTER_VALUE;
}

/** Every filter's value from the URL; for those not set or not recognized, "all" or the default. */
export function getFilterValues(filters: SectionFilter[], searchParams: ReadableSearchParams): FilterValues {
  return Object.fromEntries(
    filters.map((filter) => [filter.key, findSelectedOption(filter, searchParams)?.value ?? getUnsetValue(filter)]),
  );
}

/** Only the section's filters and required choices, as a query string for the API, e.g. "organization=EXAMPLE_B". */
export function buildFilterQuery(filters: SectionFilter[], searchParams: ReadableSearchParams): string {
  const query = new URLSearchParams();
  for (const filter of filters) {
    const value = findSelectedOption(filter, searchParams)?.value ?? filter.defaultValue;
    if (value) query.set(filter.key, value);
  }
  return query.toString();
}

/** The given values, ready for the URL: "all" and a required choice's default both mean "leave it out". */
export function toUrlFilterValues(filters: SectionFilter[], values: FilterValues): FilterValues {
  const defaults = new Map(filters.map((filter) => [filter.key, filter.defaultValue]));
  return Object.fromEntries(
    Object.entries(values).map(([key, value]) => [key, value === defaults.get(key) ? ALL_FILTER_VALUE : value]),
  );
}

/** The query string with these filter values set, and removed where the value is "All". Other keys stay. */
export function buildQueryWithFilterValues(searchParams: URLSearchParams, values: FilterValues): string {
  const next = new URLSearchParams(searchParams);
  for (const [key, value] of Object.entries(values)) {
    if (value === ALL_FILTER_VALUE) next.delete(key);
    else next.set(key, value);
  }
  return next.toString();
}

/** Whether two sets of filter values differ, e.g. a draft and what's applied. */
export function haveFilterValuesChanged(first: FilterValues, second: FilterValues): boolean {
  return Object.keys({ ...first, ...second }).some((key) => first[key] !== second[key]);
}

/**
 * A section's API query with the chosen college as its `organization`, first, for a section that reads the
 * college from the college selector rather than a filter of its own.
 */
export function withCollegeQuery(query: string, college: string): string {
  const next = new URLSearchParams({ organization: college });
  new URLSearchParams(query).forEach((value, key) => {
    if (key !== "organization") next.append(key, value);
  });
  return next.toString();
}

/** "?gender=Female", or "" when there is no query, to carry it onto another link. */
export function toQuerySuffix(query: string): string {
  return query ? `?${query}` : "";
}

/**
 * A filter's select options, with "All" first; a required choice has no "All". With the college's own values,
 * only those it has records for, plus whatever is already selected so a choice never silently disappears.
 */
export function buildFilterSelectItems(
  filter: SectionFilter,
  selectedValue: string,
  availableValues?: string[],
): FilterOption[] {
  const options = availableValues
    ? filter.options.filter((option) => availableValues.includes(option.value) || option.value === selectedValue)
    : filter.options;
  return isRequiredChoice(filter) ? options : [{ value: ALL_FILTER_VALUE, label: "All" }, ...options];
}

/** Whether any filter or required choice is set to something other than "All" or its default. */
export function hasAnyChangedValue(filters: SectionFilter[], values: FilterValues): boolean {
  return filters.some((filter) => (values[filter.key] ?? getUnsetValue(filter)) !== getUnsetValue(filter));
}

/** Chip labels used by more than one filter, such as "Unknown": alone, they don't say what they filter. */
const sharedOptionLabels = new Set(
  allSectionFilters
    .flatMap((filter) => [...new Set(filter.options.map((option) => option.label))])
    .filter((label, index, labels) => labels.indexOf(label) !== index),
);

/** Whether a chip's label needs its filter's name to make sense on its own: "Unknown", or a bare "2023–24". */
function labelNeedsFilterName(label: string): boolean {
  return sharedOptionLabels.has(label) || /^\d/.test(label);
}

/** A filter's value as a report names it: its chip's label ("Female"), or with the filter's ("Gender Unknown"). */
function nameFilterValue(filter: SectionFilter, value: string): string {
  const label = filter.options.find((option) => option.value === value)?.label;
  if (!label) return `${filter.label} ${value}`;
  return labelNeedsFilterName(label) ? `${filter.label} ${label}` : label;
}

/**
 * Which students a report counts, for the line under its title: e.g. "Filtered: Cohort year 2023–24 · Female", or
 * "All students". The college isn't named: the report's header does that. A key the app doesn't know is still named,
 * by its key, so a filtered report never reads as all students.
 */
export function describeFilters(filters: FilterValues): string {
  const known = new Set(allSectionFilters.map((filter) => filter.key));
  const named = [
    ...allSectionFilters.flatMap((filter) =>
      filters[filter.key] ? [nameFilterValue(filter, filters[filter.key])] : [],
    ),
    ...Object.entries(filters)
      .filter(([key, value]) => value && key !== "organization" && !known.has(key))
      .map(([key, value]) => `${key} ${value}`),
  ];
  return named.length > 0 ? `Filtered: ${named.join(" · ")}` : "All students";
}
