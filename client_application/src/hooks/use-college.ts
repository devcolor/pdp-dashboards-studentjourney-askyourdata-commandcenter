"use client";

import { useEffect, useRef, useSyncExternalStore } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { type CollegeCode, isCollegeCode, STARTING_COLLEGE } from "@/content/colleges";
import {
  COLLEGE_CHANGED_EVENT,
  COLLEGE_STORAGE_KEY,
  readCollege,
  resolveCollege,
  saveCollege,
} from "@/lib/college-choice";

function subscribe(onChange: () => void): () => void {
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key === COLLEGE_STORAGE_KEY) onChange();
  };
  window.addEventListener(COLLEGE_CHANGED_EVENT, onChange);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(COLLEGE_CHANGED_EVENT, onChange);
    window.removeEventListener("storage", onStorage);
  };
}

/**
 * The college chosen in the college selector, the same on every page and in every tab of the browser. It's `null`
 * until the browser's remembered choice has been read (on the server and in the first render), so nothing fetches
 * for the wrong college in the meantime.
 */
export function useCollege(): { college: CollegeCode | null; setCollege: (college: CollegeCode) => void } {
  const college = useSyncExternalStore<CollegeCode | null>(subscribe, readCollege, () => null);
  return { college, setCollege: saveCollege };
}

/**
 * The college chosen in the college selector, for a page that always needs one: the starting college for the first
 * render, before the browser's remembered choice is read. Pages follow it; none offers a college choice of its own.
 */
export function useScopeCollege(): CollegeCode {
  return useCollege().college ?? STARTING_COLLEGE;
}

/**
 * The college this page shows: one in the address wins (a shared link) and becomes the remembered choice;
 * otherwise the remembered choice. `null` until that is read. Needs a Suspense boundary, as anything reading the
 * address does.
 */
export function useChosenCollege(): CollegeCode | null {
  const { college } = useCollege();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const addressCollege = searchParams.get("organization");

  // Remembered when the address names a college, and only then: re-saving whenever the remembered choice changes
  // would make two tabs with different addresses overwrite each other's choice.
  useEffect(() => {
    if (isCollegeCode(addressCollege)) saveCollege(addressCollege);
  }, [addressCollege]);

  // After that, the address follows the remembered choice: when it changes elsewhere (another tab), an address
  // still naming the old college would leave this page showing one college and the selector another.
  const previousCollege = useRef(college);
  useEffect(() => {
    const changed = previousCollege.current !== null && college !== previousCollege.current;
    previousCollege.current = college;
    if (!changed || college === null || !isCollegeCode(addressCollege) || addressCollege === college) return;
    const query = new URLSearchParams(searchParams);
    query.set("organization", college);
    router.replace(`${pathname}?${query}`, { scroll: false });
  }, [college, addressCollege, searchParams, pathname, router]);

  return college === null ? null : resolveCollege(addressCollege, college);
}
