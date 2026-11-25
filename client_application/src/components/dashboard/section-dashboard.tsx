"use client";

import { DashboardPanelView } from "@/components/dashboard/dashboard-panel-view";
import { StatGrid } from "@/components/dashboard/stat-grid";
import { LoadError } from "@/components/load-error";
import { NoMatchingStudents } from "@/components/section/filtered-view";
import { Skeleton } from "@/components/ui/skeleton";
import type { SectionId } from "@/content/sections";
import { useDashboard } from "@/hooks/use-dashboard";
import type { Dashboard, DashboardName } from "@/lib/dashboards";
import { cn } from "@/lib/utils";

type SectionDashboardProps = {
  /** Whose filters it uses. */
  sectionId: SectionId;
  /** Which dashboard to load, e.g. a section's overview or Student Overview's momentum metrics. */
  dashboardName: DashboardName;
};

/** A dashboard from the API: stat tiles, then panels, for the section's applied filters. */
export function SectionDashboard({ sectionId, dashboardName }: SectionDashboardProps) {
  const { resource, retry } = useDashboard(dashboardName, sectionId);

  if (resource.status === "loading") return <SectionDashboardSkeleton />;
  if (resource.status === "error") {
    return (
      <LoadError
        title="This dashboard couldn't load."
        message={resource.message}
        onRetry={retry}
        className="min-h-72 rounded-2xl border"
      />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <DashboardBody dashboard={resource.data} />
    </div>
  );
}

/** A loaded dashboard's cautions, stat tiles and panels: on its page, or in a shared snapshot. */
export function DashboardBody({ dashboard }: { dashboard: Dashboard }) {
  return (
    <>
      {dashboard.notes.map((note) => (
        <p key={note} role="note" className="rounded-xl border border-dashed px-4 py-3 text-sm text-muted-foreground">
          {note}
        </p>
      ))}

      {dashboard.student_count === 0 ? (
        <NoMatchingStudents />
      ) : (
        <>
          {dashboard.stats.length > 0 && <StatGrid stats={dashboard.stats} />}
          {/* On a report page (Letter width), two charts a row, like the screen, so the PDF stays short. */}
          <div className="grid gap-4 @3xl:grid-cols-2 group-data-[sheet]/report:grid-cols-2 group-data-[sheet]/report:gap-3">
            {dashboard.panels.map((panel) => (
              <DashboardPanelView
                key={panel.title}
                panel={panel}
                className={cn(
                  panel.wide && "@3xl:col-span-2 group-data-[sheet]/report:col-span-2",
                  "break-inside-avoid",
                )}
              />
            ))}
          </div>
        </>
      )}
    </>
  );
}

function SectionDashboardSkeleton() {
  return (
    <div className="flex flex-col gap-4" aria-busy="true" aria-label="Loading dashboard">
      <Skeleton className="h-6 w-56 rounded-full" />
      <div className="grid grid-cols-2 gap-3 @2xl:grid-cols-4">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-28 rounded-2xl" />
        ))}
      </div>
      <div className="grid gap-4 @3xl:grid-cols-2">
        <Skeleton className="h-80 rounded-2xl" />
        <Skeleton className="h-80 rounded-2xl" />
      </div>
    </div>
  );
}
