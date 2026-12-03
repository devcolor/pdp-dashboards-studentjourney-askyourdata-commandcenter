import { Suspense } from "react";

import { OpenAskButton } from "@/components/app-shell/open-ask-button";
import { PageContainer } from "@/components/page-container";
import { PageHeader } from "@/components/page-header";
import { SectionBody } from "@/components/section/section-body";
import { SectionPageHeader } from "@/components/section/section-page-header";
import { SectionTabBar } from "@/components/section/section-tab-bar";
import { SharePageButton } from "@/components/share/share-page-button";
import { Skeleton } from "@/components/ui/skeleton";
import { getSectionById, type SectionId } from "@/content/sections";
import { isShareable } from "@/lib/shared-pages";

/** Written out in full so Tailwind finds them. Wide sections still fill a phone's width; from lg up they take a share of the window. */
const wideWidths = {
  "80vw": "max-w-none lg:max-w-[80vw]",
  "72vw": "max-w-none lg:max-w-[72vw]",
} as const;

/**
 * Every section page: its header for the open tab, the tabs, then the tab's content (with the filters beside it
 * on a dashboard tab).
 */
export function SectionLayout({ sectionId, children }: { sectionId: SectionId; children: React.ReactNode }) {
  const section = getSectionById(sectionId);
  const canShare = isShareable(section);

  return (
    <PageContainer className={section.width ? wideWidths[section.width] : undefined}>
      {/* It reads the open tab from the URL, which is only known in the browser on static pages. */}
      <Suspense fallback={<PageHeader title={section.title ?? section.label} />}>
        <SectionPageHeader
          sectionId={sectionId}
          action={
            (canShare || section.showsAskButton) && (
              <div className="flex flex-wrap gap-2">
                {/* It reads the URL's filters, which are only known in the browser on static pages. */}
                {canShare && (
                  <Suspense>
                    <SharePageButton sectionId={sectionId} />
                  </Suspense>
                )}
                {section.showsAskButton && <OpenAskButton />}
              </div>
            )
          }
        />
      </Suspense>
      {/* Tabs and filters read the URL's query, which is only known in the browser on static pages. */}
      <Suspense>
        <SectionTabBar sectionId={sectionId} />
        <SectionBody sectionId={sectionId}>{children}</SectionBody>
      </Suspense>
    </PageContainer>
  );
}

/** While the section is being read from the URL: the title and tab bar's shapes. */
export function SectionLayoutSkeleton() {
  return (
    <PageContainer aria-busy>
      <Skeleton className="h-10 w-48 rounded-xl" />
      <Skeleton className="h-5 w-full max-w-md rounded-lg" />
      <Skeleton className="h-10 w-full max-w-lg rounded-xl" />
    </PageContainer>
  );
}
