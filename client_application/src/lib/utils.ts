export { cn } from "cn";

/** A snake_case key as words: tutoring_participation becomes "Tutoring participation". */
export function humanizeKey(key: string): string {
  const words = key.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** A cohort as dashboards name it, by its first academic year: 2025 becomes "2025–26". */
export function cohortYearLabel(year: number): string {
  return `${year}–${String(year + 1).slice(2)}`;
}
