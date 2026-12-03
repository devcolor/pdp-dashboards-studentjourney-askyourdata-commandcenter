"use client";

import { useSyncExternalStore } from "react";

const neverChanges = () => () => {};

/**
 * True in the browser, false while the server renders, including when Next.js prerenders a page's shell. For a part
 * of a shared layout that reads the address where <Suspense> can't hold it: rendered only in the browser, it never
 * reads the address while prerendering. It shows a moment after the rest, on the first load only.
 */
export function useInBrowser(): boolean {
  return useSyncExternalStore(
    neverChanges,
    () => true,
    () => false,
  );
}
