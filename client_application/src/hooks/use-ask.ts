"use client";

import { createContext, useContext } from "react";

import type { AskState } from "@/hooks/use-ask-state";

export const AskContext = createContext<AskState | null>(null);

/** Ask's shared state, from the nearest AskProvider. */
export function useAsk(): AskState {
  const context = useContext(AskContext);
  if (!context) throw new Error("useAsk must be used inside <AskProvider>.");
  return context;
}
