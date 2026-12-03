/** The Knowledge Library's "How to use Braid" guides, in the order it lists them. Each one's text is a Markdown file in docs/guides/ (read by lib/guides.ts). */

export type GuideInfo = {
  slug: string;
  /** Which Braid feature it's about. */
  feature: string;
  /** What it covers, in a few words: the breadcrumb's "Askme What-If · How it works". */
  topic: string;
  /** Who it's written for. */
  audience: string;
  /** One sentence for its card. */
  summary: string;
  /** Under docs/guides/. */
  file: string;
};

/** Add a file under docs/guides/ and an entry here, and it appears in the Library. */
export const GUIDES: GuideInfo[] = [
  {
    slug: "how-to-use-askme-what-if",
    feature: "Askme What-If",
    topic: "How to use",
    audience: "College staff",
    summary:
      "Explore what more students doing something your college can change could mean, and how to read the answer.",
    file: "askme-what-if/how-to-use.md",
  },
  {
    slug: "how-askme-what-if-works",
    feature: "Askme What-If",
    topic: "How it works",
    audience: "Partners and stakeholders",
    summary: "How Askme What-If gets its answers, why they're estimates and not predictions, and where AI fits.",
    file: "askme-what-if/how-it-works.md",
  },
  {
    slug: "askme-what-if-for-administrators",
    feature: "Askme What-If",
    topic: "For administrators",
    audience: "Braid administrators",
    summary:
      "Who can use Askme What-If, which AI models it uses, what people see when AI can't answer, and what Braid records.",
    file: "askme-what-if/admin-guide.md",
  },
];
