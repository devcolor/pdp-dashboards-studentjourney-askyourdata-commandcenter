import { BraidBand } from "@/components/braid/braid-band";
import { CoverEnter } from "@/components/braid/cover-enter";
import { MadeWithLove } from "@/components/braid/made-with-love";
import { Wordmark } from "@/components/braid/wordmark";
import { ThemeToggle } from "@/components/theme-toggle";

/** The cover: the BRAID wordmark over a braid running across the page, and a quiet way in. */
export default function HomePage() {
  return (
    // Follows light and dark mode, in neutral greys. `isolate` keeps the braid behind the wordmark, above the page.
    <div className="relative isolate flex min-h-screen flex-col overflow-hidden bg-background text-foreground">
      <header className="flex items-center justify-end px-6 py-5 sm:px-10 lg:px-16">
        <ThemeToggle />
      </header>

      <main className="flex flex-1 flex-col items-center justify-center gap-14 px-6 py-12">
        <div className="relative flex w-full justify-center py-10">
          <BraidBand />
          {/* Nearly see-through, so the braid behind it leads. */}
          <h1 className="text-center text-[5.25rem] leading-none text-foreground/20 motion-safe:animate-fade-up sm:text-[11rem]">
            <Wordmark />
          </h1>
        </div>
        <CoverEnter className="motion-safe:animate-fade-up motion-safe:[animation-delay:300ms]" />
      </main>

      <footer className="flex flex-wrap items-center justify-between gap-4 border-t px-6 py-6 text-xs text-muted-foreground sm:px-10 lg:px-16">
        <p>
          Synthetic data: no real students. Live views flag groups under 10 students; shared links leave out groups of
          10 or fewer.
        </p>
        <MadeWithLove />
      </footer>
    </div>
  );
}
