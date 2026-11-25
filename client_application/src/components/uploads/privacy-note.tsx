import { ChevronDown, ShieldCheck } from "lucide-react";

/** What happens to student IDs, in plain terms, so a college can see it before sending anything. Closed at first. */
export function PrivacyNote() {
  return (
    <details className="group rounded-2xl border bg-card">
      <summary className="flex cursor-pointer list-none items-center gap-2 p-4 text-sm font-medium [&::-webkit-details-marker]:hidden">
        <ShieldCheck aria-hidden className="size-4 shrink-0" />
        <span className="mr-auto">This app never receives real student IDs</span>
        <ChevronDown
          aria-hidden
          className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="px-4 pb-4 pl-10 text-sm text-muted-foreground">
        <ul className="list-disc space-y-1 pl-4">
          <li>
            The college anonymizes IDs before sending, with a key only it holds: here in the browser, or on its own
            computer with <code className="text-xs">normalized-data-model/tools/anonymize_ids.py</code>. Both give the
            same result, so every file still joins.
          </li>
          <li>A file whose IDs aren&rsquo;t anonymized is rejected, and only its report is kept, never the file.</li>
          <li>Reports show row numbers, never IDs or other values.</li>
          <li>Analysts query views without student IDs; the tables that hold them refuse analysts.</li>
        </ul>
        <p className="mt-2">Before real student data: sign-in with roles, and encrypted storage.</p>
      </div>
    </details>
  );
}
