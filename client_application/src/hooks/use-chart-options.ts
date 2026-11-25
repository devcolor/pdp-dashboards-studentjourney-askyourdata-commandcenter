"use client";

import { createContext, useContext } from "react";

import type { ChartOptions } from "@/services/charts";

/** The server's chart catalog, once Chart Studio has loaded it, for every part of the studio. */
export const ChartOptionsContext = createContext<ChartOptions | null>(null);

export function useChartOptions(): ChartOptions {
  const options = useContext(ChartOptionsContext);
  if (!options) throw new Error("useChartOptions must be used inside Chart Studio, once its options have loaded.");
  return options;
}
