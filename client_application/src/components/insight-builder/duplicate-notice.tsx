import Link from "next/link";

import { Notice } from "@/components/notice";
import { studentInsightsHref } from "@/lib/ask";
import type { InsightRef } from "@/lib/insight-builder";

/** A published Student Insight already runs this query, so this one can't be published: a link opens that one. */
export function DuplicateNotice({ of }: { of: InsightRef }) {
  return (
    <Notice role="alert">
      The published Student Insight &ldquo;{of.question}&rdquo; already runs this query, so this one can&apos;t be
      published.{" "}
      <Link href={studentInsightsHref(of.question)} className="font-medium underline underline-offset-4">
        Open it in Student Insights
      </Link>
    </Notice>
  );
}
