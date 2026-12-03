import type { Metadata } from "next";
import { connection } from "next/server";
import { Suspense } from "react";

import { PageIntro } from "@/components/page-intro";
import { GuideList } from "@/components/sandbox/knowledge-library/guides";
import { PdpDataLibrary } from "@/components/sandbox/knowledge-library/pdp-data-library";
import { Skeleton } from "@/components/ui/skeleton";
import { loadGuides } from "@/lib/guides";
import { loadPdpDictionary } from "@/lib/pdp-dictionary";

export const metadata: Metadata = {
  title: "Knowledge Library",
  description: "How to use Braid, and what our data means: guides to Braid's features, and PDP's official definitions.",
};

/** The Knowledge Library, one section per group: How to use Braid, then PDP Data Definitions. More are added with the colleges. */
export default function KnowledgeLibraryPage() {
  return (
    <>
      <PageIntro eyebrow="Sandbox" title="Knowledge Library">
        <p>How to use Braid and what our data means, in one place.</p>
      </PageIntro>
      <LibrarySection
        id="how-to-use-braid"
        title="How to use Braid"
        about="Guides to Braid's features: what each one answers, and how to read what it shows."
      >
        <Suspense
          fallback={<Skeleton className="h-48 w-full rounded-2xl" aria-busy="true" aria-label="Loading the guides" />}
        >
          <Guides />
        </Suspense>
      </LibrarySection>
      <LibrarySection
        id="pdp-data-definitions"
        title="PDP Data Definitions"
        about="The official definitions from PDP (National Student Clearinghouse), for the Cohort, Course and Financial Aid files."
      >
        <Suspense
          fallback={
            <Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label="Loading the definitions" />
          }
        >
          <PdpDefinitions />
        </Suspense>
      </LibrarySection>
    </>
  );
}

function LibrarySection({
  id,
  title,
  about,
  children,
}: {
  id: string;
  title: string;
  about: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h2 id={id} className="text-2xl font-semibold tracking-tight">
          {title}
        </h2>
        <p className="max-w-3xl text-muted-foreground">{about}</p>
      </header>
      {children}
    </section>
  );
}

/** Reads docs/guides/ on each request, so an edit there shows on the next reload. */
async function Guides() {
  await connection();
  return <GuideList guides={await loadGuides()} />;
}

/** Reads data/dictionaries/pdp_*_dictionary.json on each request, so an edit there shows on the next reload. */
async function PdpDefinitions() {
  await connection();
  const { files, fields } = await loadPdpDictionary();
  return <PdpDataLibrary fields={fields} files={files} />;
}
