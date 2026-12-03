import { School } from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * Which college a page works on, e.g. "Uploading for Example College A", where a college dropdown used to be. The college
 * is chosen once, in the college selector in the top bar, for the whole app.
 */
export function ChosenCollegeNote({
  lead,
  collegeName,
  className,
}: {
  /** The words before the college's name, e.g. "Uploading for". */
  lead: string;
  /** `null` until the browser's remembered choice is read. */
  collegeName: string | null;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col gap-0.5", className)}>
      <p className="flex items-center gap-1.5 text-sm">
        <School aria-hidden className="size-4 shrink-0 text-muted-foreground" />
        <span>
          {lead} <span className="font-semibold">{collegeName ?? "…"}</span>
        </span>
      </p>
      <p className="text-xs text-muted-foreground">Change the college in the college selector.</p>
    </div>
  );
}
