import { ChevronLeft, ChevronRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type PagerProps = {
  /** 1-based. */
  page: number;
  pageCount: number;
  onPageChange: (page: number) => void;
  /** What a page is, for the label and the buttons: "Page 2 of 38", "Step 3 of 5". */
  noun?: string;
  className?: string;
};

/** ‹ Page 2 of 38 ›: previous and next, with where you are between them. */
export function Pager({ page, pageCount, onPageChange, noun = "Page", className }: PagerProps) {
  const thing = noun.toLowerCase();
  return (
    <div className={cn("flex items-center gap-1 text-xs text-muted-foreground", className)}>
      <Button
        variant="outline"
        size="sm"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
        aria-label={`Previous ${thing}`}
      >
        <ChevronLeft />
      </Button>
      <span className="px-2 tabular-nums">
        {noun} {page.toLocaleString()} of {pageCount.toLocaleString()}
      </span>
      <Button
        variant="outline"
        size="sm"
        disabled={page >= pageCount}
        onClick={() => onPageChange(page + 1)}
        aria-label={`Next ${thing}`}
      >
        <ChevronRight />
      </Button>
    </div>
  );
}
