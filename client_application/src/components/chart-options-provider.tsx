"use client";

import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { ChartOptionsContext } from "@/hooks/use-chart-options";
import { fetchChartOptions } from "@/services/charts";

/**
 * Loads the server's chart catalog (colleges, measures, the small-group minimum) and shares it with everything inside,
 * so Chart Studio and Askme draw charts and pick colleges from the same list.
 */
export function ChartOptionsProvider({ name, children }: { name: string; children: React.ReactNode }) {
  const { resource, retry } = useApiResource(fetchChartOptions);
  if (resource.status === "loading")
    return <Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label={`Loading ${name}`} />;
  if (resource.status === "error")
    return (
      <LoadError title={`${name} couldn't load.`} message={resource.message} onRetry={retry} className="min-h-96" />
    );
  return <ChartOptionsContext value={resource.data}>{children}</ChartOptionsContext>;
}
