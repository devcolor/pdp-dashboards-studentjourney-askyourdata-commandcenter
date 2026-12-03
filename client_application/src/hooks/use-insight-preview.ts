"use client";

import { useCallback, useEffect, useState } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import type { CollegeId } from "@/services/charts";
import { type InsightDefinition, type InsightPreview, previewInsight } from "@/services/insight-library";

/** How long typing pauses before the preview asks the server again. */
const SETTLE_MS = 600;

/**
 * The recipe's answer for a college as it's written: asked again once typing pauses, keeping the last answer on screen
 * meanwhile. Null until there's a recipe to preview.
 */
export function useInsightPreview(definition: InsightDefinition | null, college: CollegeId) {
  const key = definition && JSON.stringify([definition, college]);
  const [settled, setSettled] = useState(key);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(key), SETTLE_MS);
    return () => clearTimeout(timer);
  }, [key]);

  const load = useCallback((): Promise<InsightPreview | null> => {
    if (!settled) return Promise.resolve(null);
    const [recipe, forCollege] = JSON.parse(settled) as [InsightDefinition, CollegeId];
    return previewInsight(recipe, forCollege);
  }, [settled]);
  return { ...useApiResource(load), isSettling: key !== settled };
}
