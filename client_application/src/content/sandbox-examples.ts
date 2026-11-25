/** The sandbox's links, in the left sidebar and on /sandbox. Add an entry here and a new page appears in both. */

import { BookOpenText, type LucideIcon, Send } from "lucide-react";

import { GUIDES } from "@/content/guides";
import { routes } from "@/lib/routes";

type SandboxExample = {
  label: string;
  /** One sentence for the card on /sandbox. */
  description: string;
  href: string;
  icon: LucideIcon;
  /** Pages under it, named in the breadcrumb: Home › Sandbox › Knowledge Library › Askme What-If · How to use. */
  pages?: { href: string; label: string }[];
};

export const SANDBOX_EXAMPLES_HEADING = "Sandbox";

export const sandboxExamples: SandboxExample[] = [
  {
    label: "API Requests",
    description: "Requests to the server application, and what comes back.",
    href: routes.sandboxApiRequests,
    icon: Send,
  },
  {
    label: "Knowledge Library",
    description:
      "How to use Braid's features, and what our data means: PDP's official Cohort, Course and Financial Aid definitions.",
    href: routes.sandboxKnowledgeLibrary,
    icon: BookOpenText,
    pages: GUIDES.map((guide) => ({
      href: routes.sandboxGuide(guide.slug),
      label: `${guide.feature} · ${guide.topic}`,
    })),
  },
];
