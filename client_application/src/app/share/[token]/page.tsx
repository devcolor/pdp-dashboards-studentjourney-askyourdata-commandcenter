import type { Metadata } from "next";
import { Suspense } from "react";

import { SharedPage } from "@/components/share/shared-page";

export const metadata: Metadata = { title: "Shared snapshot", robots: { index: false } };

/**
 * A shared dashboard page, outside the app shell so it reads as a report: no sidebar, filters or buttons. Anyone
 * with the link can open it until it expires.
 */
export default function SharedSnapshotPage({ params }: { params: Promise<{ token: string }> }) {
  // The token is only known at request time, so it's read inside the boundary.
  return (
    <Suspense>
      <SharedPageForToken params={params} />
    </Suspense>
  );
}

async function SharedPageForToken({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <SharedPage token={token} />;
}
