/**
 * The college chosen in the college selector, remembered in this browser so it holds across pages and reloads.
 * Storage can be blocked: then the app starts on MockCollege each time.
 */

import { type CollegeCode, isCollegeCode, STARTING_COLLEGE } from "@/content/colleges";
import { readLocalStorage, writeLocalStorage } from "@/lib/local-store";

export const COLLEGE_STORAGE_KEY = "pdp.college";
/** Sent in this tab when the choice changes; other tabs hear the browser's "storage" event. */
export const COLLEGE_CHANGED_EVENT = "pdp:college-changed";

/** The remembered college, or MockCollege when there's none or it isn't a college any more. */
export function readCollege(): CollegeCode {
  const stored = readLocalStorage<unknown>(COLLEGE_STORAGE_KEY, null);
  return isCollegeCode(stored) ? stored : STARTING_COLLEGE;
}

export function saveCollege(college: CollegeCode): void {
  writeLocalStorage(COLLEGE_STORAGE_KEY, college);
  try {
    window.dispatchEvent(new Event(COLLEGE_CHANGED_EVENT));
  } catch {
    // No window (tests, server): nothing is listening.
  }
}

/**
 * Which college a page shows: a college in the address wins, so a shared link opens on its college; otherwise
 * the remembered one, otherwise MockCollege.
 */
export function resolveCollege(addressValue: string | null | undefined, storedValue: unknown): CollegeCode {
  if (isCollegeCode(addressValue)) return addressValue;
  if (isCollegeCode(storedValue)) return storedValue;
  return STARTING_COLLEGE;
}
