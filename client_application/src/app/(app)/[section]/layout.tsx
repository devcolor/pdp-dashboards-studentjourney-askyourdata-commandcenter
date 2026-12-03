import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { RequirePermission } from "@/components/auth/require-permission";
import { SectionLayout, SectionLayoutSkeleton } from "@/components/section/section-layout";
import { getSectionById, isSectionId, sections } from "@/content/sections";

/** One route for every section in content/sections.ts: /student-support, /leadership, /student-journey, /ask. */
export function generateStaticParams() {
  return sections.map((section) => ({ section: section.id }));
}

export async function generateMetadata({ params }: LayoutProps<"/[section]">): Promise<Metadata> {
  const { section: sectionId } = await params;
  return isSectionId(sectionId) ? { title: getSectionById(sectionId).label } : {};
}

/** The URL is read inside Suspense, so the frame around it can show before the section is known. */
export default function SectionRouteLayout({ children, params }: LayoutProps<"/[section]">) {
  return (
    <Suspense fallback={<SectionLayoutSkeleton />}>
      <SectionLayoutForParams params={params}>{children}</SectionLayoutForParams>
    </Suspense>
  );
}

async function SectionLayoutForParams({
  children,
  params,
}: {
  children: React.ReactNode;
  params: LayoutProps<"/[section]">["params"];
}) {
  const { section: sectionId } = await params;
  if (!isSectionId(sectionId)) notFound();
  // A page the signed-in person can't open says so instead: none of it shows, not even its header and filters.
  return (
    <RequirePermission sectionId={sectionId} fallback={<SectionLayoutSkeleton />}>
      <SectionLayout sectionId={sectionId}>{children}</SectionLayout>
    </RequirePermission>
  );
}
