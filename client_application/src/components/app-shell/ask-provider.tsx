"use client";

import { AskContext } from "@/hooks/use-ask";
import { useAskState } from "@/hooks/use-ask-state";

/** Shares Ask's state with everything in the app shell. */
export function AskProvider({ children }: { children: React.ReactNode }) {
  return <AskContext.Provider value={useAskState()}>{children}</AskContext.Provider>;
}
