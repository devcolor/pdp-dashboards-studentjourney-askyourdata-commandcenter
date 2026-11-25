"use client";

import { usePathname } from "next/navigation";

import { SectionFilterPanel, SectionFilterSheet } from "@/components/section/section-filters";
import { getSectionById, type SectionId } from "@/content/sections";
import { getActiveSectionTab } from "@/lib/sections";

/**
 * The open tab's content, with the section's filters beside it when the tab draws a dashboard: filters narrow
 * the students a dashboard counts, so a tab without one (Student Journey › College data) has none to show.
 * The column needs a wide main area (it narrows while Ask is open); below that the filters move into a sheet.
 */
export function SectionBody({ sectionId, children }: { sectionId: SectionId; children: React.ReactNode }) {
  const section = getSectionById(sectionId);
  const tab = getActiveSectionTab(section, usePathname());
  if (section.filters.length === 0 || !tab?.dashboard) return children;

  return (
    <div className="grid gap-6 @3xl:grid-cols-[14rem_minmax(0,1fr)]">
      {/* Stays in view while the dashboard scrolls. */}
      <div className="sticky top-6 hidden self-start @3xl:block">
        <SectionFilterPanel sectionId={sectionId} />
      </div>
      <div className="flex min-w-0 flex-col gap-4">
        <div className="@3xl:hidden">
          <SectionFilterSheet sectionId={sectionId} />
        </div>
        {children}
      </div>
    </div>
  );
}
