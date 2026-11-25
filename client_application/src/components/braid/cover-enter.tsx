"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ArrowRight } from "lucide-react";

import { routes } from "@/lib/routes";
import { cn } from "@/lib/utils";

import "./braid.css";

/** The cover's way in: a round arrow with a breathing ring, and the Enter key, which does the same. */
export function CoverEnter({ className }: { className?: string }) {
  const router = useRouter();

  // Enter goes in only when nothing is focused, so it never takes over a focused link or button.
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Enter" && document.activeElement === document.body) router.push(routes.landing);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [router]);

  return (
    <div className={cn("flex flex-col items-center gap-3", className)}>
      <Link
        href={routes.landing}
        aria-label="Enter"
        className="braid-breathe relative flex size-14 items-center justify-center rounded-full border bg-background/60 backdrop-blur transition-colors hover:bg-foreground hover:text-background focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
      >
        <ArrowRight className="size-5" aria-hidden />
      </Link>
      <p className="text-xs text-muted-foreground">
        or press <kbd className="rounded border px-1.5 py-0.5 font-mono text-[11px]">Enter ↵</kbd>
      </p>
    </div>
  );
}
