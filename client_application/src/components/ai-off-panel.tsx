import { Info } from "lucide-react";

import { Panel } from "@/components/panel";

/**
 * AI can't be used here right now, said calmly: a choice or a setting, not a failure. No red, no retry: what still
 * works, then who can change it.
 */
export function AiOffPanel({ title, body, fix }: { title: string; body: string; fix: string }) {
  return (
    <Panel aria-labelledby="ai-off-heading" className="gap-2">
      <h2 id="ai-off-heading" className="flex items-center gap-2 font-semibold tracking-tight">
        <Info aria-hidden className="size-4 shrink-0 text-muted-foreground" />
        {title}
      </h2>
      <p className="text-sm text-balance">{body}</p>
      <p className="text-xs text-muted-foreground">{fix}</p>
    </Panel>
  );
}
