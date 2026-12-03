import Link from "next/link";
import type { ReactNode } from "react";

import { MadeWithLove } from "@/components/braid/made-with-love";
import { Wordmark } from "@/components/braid/wordmark";
import { ThemeToggle } from "@/components/theme-toggle";
import { brand } from "@/content/brand";
import { routes } from "@/lib/routes";

/**
 * The frame around the pages outside the app shell (sign in, set your password): the theme toggle top right, as on
 * the cover, the BRAID wordmark above the card, leading back to the cover, and the made-with-love credit below.
 */
export function AuthFrame({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col bg-background text-foreground">
      <header className="flex justify-end px-6 py-5 sm:px-10">
        <ThemeToggle />
      </header>
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center gap-6 px-6 pb-24">
        <Link href={routes.home} aria-label={`${brand.name} home`} className="self-start">
          <Wordmark className="text-4xl text-foreground/70" />
        </Link>
        {children}
      </main>
      <footer className="flex justify-center px-6 py-6">
        <MadeWithLove />
      </footer>
    </div>
  );
}
