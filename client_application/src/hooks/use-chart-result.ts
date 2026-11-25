"use client";

import { useCallback } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import type { CollegeId, ChartRequestSpec } from "@/services/charts";
import { runChart } from "@/services/charts";

/** The chart the server builds from a spec, run again when the spec or college changes (not the kind: it's drawing). */
export function useChartResult(spec: ChartRequestSpec, college: CollegeId) {
  const key = JSON.stringify([spec, college]);
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds everything the request sends
  const load = useCallback(() => runChart(spec, college), [key]);
  return useApiResource(load);
}
