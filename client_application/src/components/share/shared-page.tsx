"use client";

import { Download, FileQuestion } from "lucide-react";
import { useCallback, useEffect } from "react";

import { Wordmark } from "@/components/braid/wordmark";
import { DashboardBody } from "@/components/dashboard/section-dashboard";
import { EmptyState } from "@/components/empty-state";
import { LoadError } from "@/components/load-error";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { describeFilters } from "@/lib/filters";
import { formatAsOf, type ReportSnapshot, toReportSnapshot } from "@/lib/shared-pages";
import { cn } from "@/lib/utils";
import { fetchSharedPage } from "@/services/shared-pages";

/** Prints light even when the app is in dark mode: a PDF is a document, and dark pages print poorly. */
function usePrintInLight() {
  useEffect(() => {
    const root = document.documentElement;
    let wasDark = false;
    const before = () => {
      wasDark = root.classList.contains("dark");
      root.classList.remove("dark");
    };
    const after = () => {
      if (wasDark) root.classList.add("dark");
    };
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);
}

/** /share/<token>: the shared page as its link opens it, or why it can't. */
export function SharedPage({ token }: { token: string }) {
  const load = useCallback(() => fetchSharedPage(token), [token]);
  const { resource, retry } = useApiResource(load);
  usePrintInLight();

  const snapshot = resource.status === "success" ? toReportSnapshot(resource.data) : null;

  // Opened from "Download PDF": print once the charts have drawn.
  useEffect(() => {
    if (!snapshot || new URLSearchParams(window.location.search).get("print") !== "1") return;
    const timer = window.setTimeout(() => window.print(), 800);
    return () => window.clearTimeout(timer);
  }, [snapshot]);

  if (resource.status === "loading") {
    return (
      <main className="mx-auto flex max-w-3xl flex-col gap-4 px-6 py-16" aria-busy>
        <Skeleton className="h-10 w-64 rounded-xl" />
        <Skeleton className="h-96 w-full rounded-2xl" />
      </main>
    );
  }
  if (resource.status === "error") {
    const isMissing = resource.httpStatus === 404;
    return (
      <main className="mx-auto flex min-h-svh max-w-xl items-center px-6">
        {isMissing ? (
          <EmptyState
            icon={FileQuestion}
            title="This link isn't here"
            description="It may have expired. Ask whoever shared it for a new one."
          />
        ) : (
          <LoadError title="This shared page couldn't load." message={resource.message} onRetry={retry} />
        )}
      </main>
    );
  }
  return snapshot && <SharedReport snapshot={snapshot} />;
}

/**
 * The shared page: a slim bar to download it, then the report as a Letter page on a grey desk. The page on screen
 * is exactly as wide as the printed one, so charts draw once at their final size and the PDF matches what you see.
 */
function SharedReport({ snapshot }: { snapshot: ReportSnapshot }) {
  return (
    <div className="min-h-svh bg-muted/60 print:bg-transparent">
      <PageSetup snapshot={snapshot} />
      <div className="sticky top-0 z-10 border-b bg-background/90 backdrop-blur print:hidden">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-6 py-3 sm:px-10">
          <p className="text-sm text-muted-foreground">
            Shared snapshot · <Wordmark />
          </p>
          <Button type="button" variant="outline" size="sm" onClick={() => window.print()}>
            <Download aria-hidden />
            Download PDF
          </Button>
        </div>
      </div>
      <div className="overflow-x-auto px-4 py-10 print:overflow-visible print:p-0">
        <ReportDocument snapshot={snapshot} asSheet />
      </div>
    </div>
  );
}

/** The printed page's side margin, used on screen too so the two match. */
const SHEET_MARGIN = "0.6in";

/**
 * Letter paper, and on each sheet a footer: the college, the report, its date and the page number. The side margin
 * is the report's own padding, not the page's, so it holds whatever Chrome's "Margins" is set to; the footer is
 * indented to line up with it. The empty top boxes take the place of Chrome's own date and title header.
 */
function PageSetup({ snapshot }: { snapshot: ReportSnapshot }) {
  const footer = [snapshot.college, snapshot.title, `As of ${formatAsOf(snapshot.asOf)}`].filter(Boolean).join(" · ");
  // JSON.stringify makes it a safe CSS string; "<" is escaped so it can't close the style tag.
  const quoted = JSON.stringify(footer).replace(/</g, "\\3C ");
  return (
    <style>{`
      @page {
        size: letter portrait;
        margin: ${SHEET_MARGIN} 0 0.75in;
        @top-left { content: ""; }
        @top-center { content: ""; }
        @top-right { content: ""; }
        @bottom-left { content: ${quoted}; padding-left: ${SHEET_MARGIN}; font: 8pt system-ui, sans-serif; color: #6b7280; }
        @bottom-right { content: "Page " counter(page) " of " counter(pages); padding-right: ${SHEET_MARGIN}; font: 8pt system-ui, sans-serif; color: #6b7280; }
      }
    `}</style>
  );
}

/**
 * A printed report is white paper in either theme: in print it takes the light theme's colors, so dark mode doesn't
 * print dark cards and white bars. Chart series keep their own colors.
 */
const printsOnWhitePaper =
  "print:[--background:oklch(1_0_0)] print:[--foreground:oklch(0.145_0_0)] print:[--card:oklch(1_0_0)] print:[--card-foreground:oklch(0.145_0_0)] print:[--muted:oklch(0.97_0_0)] print:[--muted-foreground:oklch(0.556_0_0)] print:[--border:oklch(0.922_0_0)] print:bg-white print:text-foreground";

/** The snapshot as a report: the college, the title, "As of" a date, then each tab's numbers. Shared and previewed alike. */
export function ReportDocument({ snapshot, asSheet = false }: { snapshot: ReportSnapshot; asSheet?: boolean }) {
  const asOf = formatAsOf(snapshot.asOf);
  return (
    <article
      data-sheet={asSheet || undefined}
      className={cn(
        "group/report @container mx-auto flex flex-col",
        printsOnWhitePaper,
        asSheet
          ? // 8.5in wide with the side margins as padding, kept in print: the same 7.3in of content on screen and on paper.
            "w-[8.5in] min-h-[11in] gap-6 bg-background p-[0.6in] shadow-sm ring-1 ring-foreground/5 print:min-h-0 print:w-auto print:py-0 print:shadow-none print:ring-0"
          : "w-full max-w-5xl gap-12 px-6 py-12 sm:px-10",
      )}
    >
      <header className="flex flex-col gap-3 border-b pb-8 group-data-[sheet]/report:gap-1.5 group-data-[sheet]/report:pb-4">
        {snapshot.college && (
          <p className="text-sm font-medium tracking-widest text-muted-foreground uppercase">{snapshot.college}</p>
        )}
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl group-data-[sheet]/report:text-3xl">
          {snapshot.title}
        </h1>
        {/* So nobody reads a filtered view as the whole college. */}
        <p data-filters className="font-medium group-data-[sheet]/report:text-sm">
          {describeFilters(snapshot.filters)}
        </p>
        <p className="text-lg group-data-[sheet]/report:text-sm">As of {asOf}</p>
        {snapshot.tabs.length > 1 && (
          <p className="text-sm text-muted-foreground">{snapshot.tabs.map((tab) => tab.label).join(" · ")}</p>
        )}
      </header>

      {snapshot.tabs.map((tab, index) => (
        <section
          key={tab.dashboard.name}
          aria-labelledby={`shared-${tab.dashboard.name}`}
          // Each tab after the first starts a new sheet in the PDF.
          className={cn("flex flex-col gap-5 group-data-[sheet]/report:gap-3", index > 0 && "print:break-before-page")}
        >
          <div className="flex flex-col gap-1">
            <h2
              id={`shared-${tab.dashboard.name}`}
              className="text-2xl font-semibold tracking-tight group-data-[sheet]/report:text-lg"
            >
              {tab.label}
            </h2>
            {tab.description && (
              <p className="text-muted-foreground group-data-[sheet]/report:text-sm">{tab.description}</p>
            )}
          </div>
          <DashboardBody dashboard={tab.dashboard} />
        </section>
      ))}

      <footer className="flex flex-col gap-1 border-t pt-6 text-xs text-muted-foreground break-inside-avoid group-data-[sheet]/report:gap-0.5 group-data-[sheet]/report:pt-3 group-data-[sheet]/report:text-[0.65rem]">
        <p className="font-medium text-foreground">Figures as of {asOf}. They don&rsquo;t change after sharing.</p>
        {snapshot.dataUpdatedAt && <p>Based on data last updated {formatAsOf(snapshot.dataUpdatedAt)}.</p>}
        <p>
          {/* A preview is the live page: small groups are only left out once it's shared. */}
          {snapshot.privacyRule ?? "Small groups are left out once it's shared."} Synthetic data: not real students.
        </p>
        <p>
          Made with <Wordmark />.
        </p>
      </footer>
    </article>
  );
}
