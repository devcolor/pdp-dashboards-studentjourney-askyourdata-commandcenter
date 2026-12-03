"use client";

import { Download, ExternalLink, Eye, Link2, Share2 } from "lucide-react";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { CopyButton } from "@/components/copy-button";
import { ReportDocument } from "@/components/share/shared-page";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { getSectionById, type SectionId } from "@/content/sections";
import { useSectionFilters } from "@/hooks/use-section-filters";
import { describeError } from "@/lib/errors";
import { getActiveSectionTab, tabsForCollege } from "@/lib/sections";
import {
  buildPreview,
  collegeName,
  formatAsOf,
  type ReportSnapshot,
  shareableTabs,
  sharedPagePath,
} from "@/lib/shared-pages";
import { createSharedPage } from "@/services/shared-pages";

type SharedLink = { url: string; expiresAt: string };

/**
 * What sharing gave: the link to copy, or why there isn't one, such as a view too small to share (the server's own
 * words). A reason always shows in place of a link.
 */
export function ShareResult({ error, link }: { error: string | null; link: SharedLink | null }) {
  if (error) {
    return (
      <p role="alert" className="-mt-2 text-sm text-destructive">
        {error}
      </p>
    );
  }
  if (!link) return null;
  return (
    <div className="flex flex-col gap-2 rounded-xl border bg-muted/40 p-4">
      <p className="text-sm font-medium">Anyone with this link can view the snapshot</p>
      <p className="truncate rounded-lg border bg-background px-3 py-2 font-mono text-xs">{link.url}</p>
      <div className="flex flex-wrap gap-2">
        <CopyButton text={link.url} label="Copy link" />
        <Button variant="ghost" nativeButton={false} render={<a href={link.url} target="_blank" rel="noreferrer" />}>
          <ExternalLink aria-hidden />
          Open
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">It works until {formatAsOf(link.expiresAt)}.</p>
    </div>
  );
}

/**
 * Share on a dashboard page: pick all of its tabs or just some, preview the clean snapshot, then get a link or a PDF,
 * with the numbers as of today and no filters or buttons. The server freezes the numbers when a link or PDF is made;
 * Preview saves nothing.
 */
export function SharePageButton({ sectionId }: { sectionId: SectionId }) {
  const section = getSectionById(sectionId);
  const pathname = usePathname();
  const { appliedFilterQuery, college: chosenCollege } = useSectionFilters(section);
  // Only the chosen college's views can be shared: another college's view never shows here.
  const forCollege = tabsForCollege(section, chosenCollege);
  const tabs = shareableTabs(section).filter((tab) => forCollege.includes(tab));
  const currentTab = getActiveSectionTab(section, pathname);

  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState<string[]>([]);
  const [busy, setBusy] = useState<"preview" | "link" | "pdf" | null>(null);
  const [preview, setPreview] = useState<ReportSnapshot | null>(null);
  const [link, setLink] = useState<SharedLink | null>(null);
  const [error, setError] = useState<string | null>(null);

  const college = collegeName(chosenCollege ?? undefined);
  const pickedTabs = tabs.filter((tab) => picked.includes(tab.slug));

  function start() {
    // Start on the tab you're looking at; All picks the rest.
    // The open tab only if it's one that can be shared here (another college's view isn't listed).
    const isListed = tabs.some((tab) => tab.slug === currentTab?.slug);
    setPicked(currentTab && isListed ? [currentTab.slug] : tabs.map((tab) => tab.slug));
    setPreview(null);
    setLink(null);
    setError(null);
    setOpen(true);
  }

  function changePicks(next: string[]) {
    setPicked(next);
    setLink(null);
  }

  async function showPreview() {
    setBusy("preview");
    setError(null);
    try {
      setPreview(await buildPreview(section, pickedTabs, appliedFilterQuery, college));
    } catch (caught) {
      setError(describeError(caught, "The preview couldn't load."));
    } finally {
      setBusy(null);
    }
  }

  async function share(kind: "link" | "pdf") {
    // Opened right away, so the browser doesn't block it as a pop-up once the server answers.
    const pdfWindow = kind === "pdf" ? window.open("", "_blank") : null;
    setBusy(kind);
    setError(null);
    try {
      const created = await createSharedPage({
        page: section.label,
        dashboards: pickedTabs.map((tab) => tab.dashboard),
        filters: Object.fromEntries(new URLSearchParams(appliedFilterQuery)),
      });
      if (kind === "pdf") {
        if (pdfWindow) pdfWindow.location.href = sharedPagePath(created.token, { print: true });
      } else {
        setLink({ url: `${window.location.origin}${sharedPagePath(created.token)}`, expiresAt: created.expires_at });
        setPreview(null);
      }
    } catch (caught) {
      pdfWindow?.close();
      // Back from the preview to the sheet, where the reason shows in place of a link.
      setLink(null);
      setPreview(null);
      setError(describeError(caught, "The snapshot couldn't be made."));
    } finally {
      setBusy(null);
    }
  }

  // The same two buttons in the panel and on the preview.
  const shareButtons = (
    <>
      <Button type="button" disabled={picked.length === 0 || busy !== null} onClick={() => share("link")}>
        <Link2 aria-hidden />
        {busy === "link" ? "Making the link…" : "Create link"}
      </Button>
      <Button
        type="button"
        variant="outline"
        disabled={picked.length === 0 || busy !== null}
        onClick={() => share("pdf")}
      >
        <Download aria-hidden />
        {busy === "pdf" ? "Making the PDF…" : "Download PDF"}
      </Button>
    </>
  );

  return (
    <>
      <Button type="button" variant="outline" onClick={start}>
        <Share2 aria-hidden />
        Share
      </Button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="right" className="w-full overflow-y-auto data-[side=right]:sm:max-w-md">
          <SheetHeader>
            <SheetTitle>Share</SheetTitle>
            <SheetDescription>The numbers as of today, with this page&rsquo;s filters.</SheetDescription>
          </SheetHeader>

          <div className="flex flex-col gap-6 px-4 pb-6">
            <fieldset className="flex flex-col gap-2">
              <legend className="mb-2 text-sm font-medium">Pages to include</legend>
              <label className="flex items-center gap-2.5 rounded-lg border px-3 py-2 text-sm font-medium">
                <input
                  type="checkbox"
                  className="size-4"
                  checked={picked.length === tabs.length}
                  onChange={(event) => changePicks(event.target.checked ? tabs.map((tab) => tab.slug) : [])}
                />
                All pages ({tabs.length})
              </label>
              <ul className="flex flex-col divide-y rounded-lg border">
                {tabs.map((tab) => (
                  <li key={tab.slug}>
                    <label className="flex items-start gap-2.5 px-3 py-2 text-sm">
                      <input
                        type="checkbox"
                        className="mt-0.5 size-4"
                        checked={picked.includes(tab.slug)}
                        onChange={(event) =>
                          // Kept in tab order, whatever order they're ticked in.
                          changePicks(
                            tabs
                              .map((each) => each.slug)
                              .filter((slug) => (slug === tab.slug ? event.target.checked : picked.includes(slug))),
                          )
                        }
                      />
                      <span className="flex flex-col">
                        <span>{tab.label}</span>
                        {tab.description && <span className="text-xs text-muted-foreground">{tab.description}</span>}
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            </fieldset>

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={picked.length === 0 || busy !== null}
                onClick={showPreview}
              >
                <Eye aria-hidden />
                {busy === "preview" ? "Loading the preview…" : "Preview"}
              </Button>
              {shareButtons}
            </div>
            {picked.length === 0 && <p className="-mt-4 text-xs text-muted-foreground">Pick at least one page.</p>}
            <ShareResult error={error} link={link} />
          </div>
        </SheetContent>
      </Sheet>

      {/* The report as it will be shared, over the page, with nothing saved yet. */}
      <Sheet open={preview !== null} onOpenChange={(isOpen) => !isOpen && setPreview(null)}>
        <SheetContent
          side="right"
          showCloseButton={false}
          className="w-full gap-0 overflow-y-auto bg-background data-[side=right]:sm:max-w-5xl"
        >
          <SheetHeader className="sticky top-0 z-10 flex-row flex-wrap items-center justify-between gap-3 border-b bg-background/95 backdrop-blur">
            <div className="flex flex-col gap-0.5">
              <SheetTitle>Preview</SheetTitle>
              <SheetDescription>Not shared yet. This is what people will see.</SheetDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="ghost" onClick={() => setPreview(null)}>
                Back
              </Button>
              {shareButtons}
            </div>
          </SheetHeader>
          {preview && <ReportDocument snapshot={preview} />}
        </SheetContent>
      </Sheet>
    </>
  );
}
