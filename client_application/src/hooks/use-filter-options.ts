"use client";

import { useCallback } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import { fetchFilterOptions } from "@/services/dashboards";

/** What each filter can be set to at this college, or nothing while loading or if it can't be loaded. */
export function useFilterOptions(organization: string | undefined): Record<string, string[]> | undefined {
  const loadOptions = useCallback(
    () => (organization ? fetchFilterOptions(organization) : Promise.resolve(undefined)),
    [organization],
  );
  const { resource } = useApiResource(loadOptions);
  return resource.status === "success" ? resource.data : undefined;
}
