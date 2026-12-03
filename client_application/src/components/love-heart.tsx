import { Heart } from "lucide-react";

import { cn } from "@/lib/utils";

/** The ♥ in "made with love": black in light mode, a warm white in dark mode. */
export function LoveHeart({ className }: { className?: string }) {
  return (
    <Heart
      role="img"
      aria-label="love"
      className={cn("inline size-3 -translate-y-px fill-current text-black dark:text-[oklch(0.95_0.03_75)]", className)}
    />
  );
}
