"use client";

import { MeContext, useMeState } from "@/hooks/use-me";

/** Shares who's signed in with everything in the app shell. */
export function MeProvider({ children }: { children: React.ReactNode }) {
  return <MeContext.Provider value={useMeState()}>{children}</MeContext.Provider>;
}
