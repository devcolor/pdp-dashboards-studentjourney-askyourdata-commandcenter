"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { EXAMPLE_QUERIES } from "@/lib/sql-workspace";

// Enough to show the range without crowding the editor; the rest open on request.
const SHOWN_AT_FIRST = 4;

/** Starting points for the editor: a few at first, all on request. Picking one replaces the SQL. */
export function ExampleQueries({ onPick }: { onPick: (sql: string) => void }) {
  const [showAll, setShowAll] = useState(false);
  const shown = showAll ? EXAMPLE_QUERIES : EXAMPLE_QUERIES.slice(0, SHOWN_AT_FIRST);
  const hidden = EXAMPLE_QUERIES.length - SHOWN_AT_FIRST;

  return (
    <section aria-labelledby="example-queries" className="flex flex-col gap-2">
      <h3 id="example-queries" className="text-xs font-medium text-muted-foreground">
        Example queries
      </h3>
      <div className="flex flex-wrap gap-2">
        {shown.map((example) => (
          <Button key={example.title} type="button" variant="outline" size="sm" onClick={() => onPick(example.sql)}>
            {example.title}
          </Button>
        ))}
        {hidden > 0 && (
          <Button type="button" variant="ghost" size="sm" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
            {showAll ? "Show fewer" : `Show all ${EXAMPLE_QUERIES.length}`}
          </Button>
        )}
      </div>
    </section>
  );
}
