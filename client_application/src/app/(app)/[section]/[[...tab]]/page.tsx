import { notFound, redirect } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";

import { SectionTabContent } from "@/components/section/section-tab-content";
import { getSectionById, isSectionId } from "@/content/sections";
import { getSectionTabStaticParams, resolveSectionTab } from "@/lib/sections";

export function generateStaticParams({ params }: { params: { section: string } }) {
  return isSectionId(params.section) ? getSectionTabStaticParams(getSectionById(params.section)) : [];
}

/** A section's tab: /leadership is its first tab, /leadership/credits-year-one another. */
export default function SectionTabRoutePage({ params }: PageProps<"/[section]/[[...tab]]">) {
  return (
    <Suspense>
      <SectionTabForParams params={params} />
      <RequestTimeMetadataMarker />
    </Suspense>
  );
}

/** Renders nothing. It tells Next.js the section's title, read from the URL in generateMetadata, is meant to arrive at request time. */
async function RequestTimeMetadataMarker() {
  await connection();
  return null;
}

async function SectionTabForParams({ params }: { params: PageProps<"/[section]/[[...tab]]">["params"] }) {
  const { section: sectionId, tab: tabSegments } = await params;
  if (!isSectionId(sectionId)) notFound();

  const section = getSectionById(sectionId);
  const resolution = resolveSectionTab(section, tabSegments);
  if (resolution.status === "not-found") notFound();
  if (resolution.status === "redirect-to-section-root") redirect(section.href);
  return <SectionTabContent sectionId={sectionId} tab={resolution.tab} />;
}
