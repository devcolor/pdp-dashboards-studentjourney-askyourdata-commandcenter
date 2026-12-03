import type { Metadata } from "next";
import Link from "next/link";

import { IconTile } from "@/components/icon-tile";
import { PageIntro } from "@/components/page-intro";
import { sandboxExamples } from "@/content/sandbox-examples";
import { cardSurfaceClasses } from "@/lib/surfaces";
import { cn } from "@/lib/utils";

export const metadata: Metadata = {
  title: "Sandbox",
  description: "Developer tools: requests to the server, and what our data means.",
};

export default function SandboxPage() {
  return (
    <>
      <PageIntro title="Sandbox">
        <p>Developer tools: requests to the server, and what our data means.</p>
      </PageIntro>
      <ul className="grid gap-4 sm:grid-cols-2">
        {sandboxExamples.map((example) => (
          <li key={example.href}>
            <Link
              href={example.href}
              className={cn(
                cardSurfaceClasses,
                "flex h-full flex-col gap-3 p-6 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
              )}
            >
              <IconTile icon={example.icon} />
              <span className="font-medium">{example.label}</span>
              <span className="text-sm text-muted-foreground">{example.description}</span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
