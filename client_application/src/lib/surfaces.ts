/** Shared surface styles, so every card looks and responds the same. */

/** A card that lifts gently on hover: a slightly stronger edge and a faint fill, set per mode in globals.css. */
export const cardSurfaceClasses =
  "rounded-2xl border bg-card transition-colors duration-200 hover:border-surface-hover-border hover:bg-surface-hover";

/** A rounded choice chip: filled when selected, otherwise an outline that darkens on hover. */
export function chipClasses(selected = false): string {
  return [
    "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm transition-colors",
    selected
      ? "border-foreground bg-foreground text-background"
      : "text-muted-foreground hover:border-foreground/40 hover:text-foreground",
  ].join(" ");
}
