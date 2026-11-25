import type { ReactNode } from "react";

import { AskCanvas } from "@/components/ask/ask-canvas";
import { AskmeAnalyst } from "@/components/askme-analyst/askme-analyst";
import { ChartStudio } from "@/components/chart-studio/chart-studio";
import { AiSettings } from "@/components/command-center/ai-settings";
import { People } from "@/components/command-center/people";
import { PeopleDirectory } from "@/components/command-center/people-directory";
import { RolesAndAccess } from "@/components/command-center/roles-and-access";
import { UsageAndActivity } from "@/components/command-center/usage-and-activity";
import { WhatIf } from "@/components/what-if/what-if";
import { InsightList } from "@/components/ask/insight-list";
import { InsightBuilder } from "@/components/insight-builder/insight-builder";
import { SectionDashboard } from "@/components/dashboard/section-dashboard";
import { CollegeDatasets } from "@/components/journey/college-datasets";
import { JoinedSources } from "@/components/journey/joined-sources";
import { CollegeTabGuard } from "@/components/section/college-tab-guard";
import { SectionTabPlaceholder } from "@/components/section/section-tab-placeholder";
import { SqlWorkspace } from "@/components/sql-workspace/sql-workspace";
import { TableExplorer } from "@/components/sql-workspace/table-explorer";
import { CollegeUpload } from "@/components/uploads/college-upload";
import { HowUploadsWork } from "@/components/uploads/how-uploads-work";
import type { SectionId, SectionTab } from "@/content/sections";
import { showsJoinedSources } from "@/lib/sections";

/** Tabs that aren't API dashboards, keyed "section/tab". */
const customTabContent: Record<string, () => ReactNode> = {
  "askme/canvas": () => <AskCanvas />,
  "askme/top-insights": () => <InsightList />,
  "askme-with-ai/analyst": () => <AskmeAnalyst />,
  "askme-with-ai/what-if": () => <WhatIf />,
  "analyst-workspace/sql-playground": () => <SqlWorkspace />,
  "analyst-workspace/table-explorer": () => <TableExplorer />,
  "analyst-workspace/data-uploads": () => <CollegeUpload />,
  "analyst-workspace/how-uploads-work": () => <HowUploadsWork />,
  "analyst-workspace/chart-studio": () => <ChartStudio />,
  "analyst-workspace/insight-builder": () => <InsightBuilder />,
  "student-journey/resources": () => <CollegeDatasets />,
  "command-center/people-directory": () => <PeopleDirectory />,
  "command-center/people": () => <People />,
  "command-center/roles-and-access": () => <RolesAndAccess />,
  "command-center/ai-settings": () => <AiSettings />,
  "command-center/usage-and-activity": () => <UsageAndActivity />,
};

/**
 * What a tab shows: the dashboard its config names, its custom content, or until it's built, a placeholder
 * saying what it will show.
 */
export function SectionTabContent({ sectionId, tab }: { sectionId: SectionId; tab: SectionTab }) {
  const renderCustomContent = customTabContent[`${sectionId}/${tab.slug}`];
  const content = tab.dashboard ? (
    <SectionDashboard key={tab.dashboard} sectionId={sectionId} dashboardName={tab.dashboard} />
  ) : renderCustomContent ? (
    renderCustomContent()
  ) : (
    <SectionTabPlaceholder tab={{ label: tab.label, description: tab.description }} />
  );
  // Every Student Journey tab checks it's for the chosen college. Only the Overview says, above its content, that the
  // page joins PDP to the college's own files; the other tabs go straight to their view.
  if (sectionId !== "student-journey") return content;
  return (
    <div className="flex flex-col gap-5">
      <CollegeTabGuard sectionId={sectionId} tab={tab}>
        {showsJoinedSources(sectionId, tab.slug) && <JoinedSources />}
        {content}
      </CollegeTabGuard>
    </div>
  );
}
