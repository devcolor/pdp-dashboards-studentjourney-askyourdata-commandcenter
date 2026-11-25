import { ChevronLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";

import { PageIntro } from "@/components/page-intro";
import { GuideArticle } from "@/components/sandbox/knowledge-library/guides";
import { Skeleton } from "@/components/ui/skeleton";
import { GUIDES } from "@/content/guides";
import { loadGuide } from "@/lib/guides";
import { routes } from "@/lib/routes";

/** One page per guide in content/guides.ts. */
export function generateStaticParams() {
  return GUIDES.map((guide) => ({ guide: guide.slug }));
}

export async function generateMetadata({ params }: PageProps<"/sandbox/knowledge-library/[guide]">): Promise<Metadata> {
  const { guide: slug } = await params;
  const guide = GUIDES.find((each) => each.slug === slug);
  return guide ? { title: `${guide.feature} guide`, description: guide.summary } : {};
}

/** One "How to use Braid" guide from the Knowledge Library, read from docs/guides/. */
export default function GuidePage({ params }: PageProps<"/sandbox/knowledge-library/[guide]">) {
  return (
    <>
      <Link
        href={routes.sandboxKnowledgeLibrary}
        className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ChevronLeft aria-hidden className="size-4" />
        Knowledge Library
      </Link>
      <Suspense
        fallback={<Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label="Loading the guide" />}
      >
        <GuideForParams params={params} />
      </Suspense>
    </>
  );
}

/** Reads the guide's file on each request, so an edit there shows on the next reload. */
async function GuideForParams({ params }: Pick<PageProps<"/sandbox/knowledge-library/[guide]">, "params">) {
  await connection();
  const guide = await loadGuide((await params).guide);
  if (!guide) notFound();
  return (
    <>
      <PageIntro eyebrow={`How to use Braid · ${guide.feature}`} title={guide.title} size="sm">
        <p>{guide.summary}</p>
      </PageIntro>
      <GuideArticle guide={guide} />
    </>
  );
}
