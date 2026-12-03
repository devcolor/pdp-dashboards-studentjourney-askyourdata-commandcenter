import { BookOpen } from "lucide-react";
import Link from "next/link";

import { FormattedText } from "@/components/formatted-text";
import { IconTile } from "@/components/icon-tile";
import { Pill } from "@/components/pill";
import type { Guide, GuideBlock } from "@/lib/guides";
import { routes } from "@/lib/routes";
import { cardSurfaceClasses } from "@/lib/surfaces";
import { cn } from "@/lib/utils";

/** The Library's "How to use Braid" shelf: one card per guide. */
export function GuideList({ guides }: { guides: Guide[] }) {
  return (
    <ul className="grid gap-4 @2xl:grid-cols-2">
      {guides.map((guide) => (
        <li key={guide.slug}>
          <Link
            href={routes.sandboxGuide(guide.slug)}
            className={cn(
              cardSurfaceClasses,
              "flex h-full flex-col gap-3 p-6 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
            )}
          >
            <IconTile icon={BookOpen} />
            <span className="flex flex-wrap gap-2">
              <Pill>{guide.feature}</Pill>
              <Pill>For {guide.audience.toLowerCase()}</Pill>
            </span>
            <span className="font-medium">{guide.title}</span>
            <span className="text-sm text-muted-foreground">{guide.summary}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** A guide to read: its sections listed first (beside it on a wide page), then its blocks. */
export function GuideArticle({ guide }: { guide: Guide }) {
  const sections = guide.blocks.flatMap((block) => (block.type === "heading" && block.level === 2 ? [block] : []));
  return (
    <div className="grid items-start gap-8 @4xl:grid-cols-[1fr_14rem]">
      {sections.length > 1 && (
        <nav aria-label="On this page" className="flex flex-col gap-2 text-sm @4xl:sticky @4xl:top-6 @4xl:order-last">
          <p className="font-medium">On this page</p>
          <ul className="flex flex-col gap-1.5 border-l pl-3">
            {sections.map((section) => (
              <li key={section.id}>
                <a href={`#${section.id}`} className="text-muted-foreground hover:text-foreground">
                  {section.text}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      )}
      <article className="flex max-w-3xl min-w-0 flex-col gap-4 text-sm leading-relaxed @xl:text-base">
        {guide.blocks.map((block, index) => (
          <Block key={index} block={block} />
        ))}
      </article>
    </div>
  );
}

function Block({ block }: { block: GuideBlock }) {
  switch (block.type) {
    case "heading":
      return block.level === 2 ? (
        <h2 id={block.id} className="mt-6 scroll-mt-6 text-xl font-semibold tracking-tight">
          {block.text}
        </h2>
      ) : (
        <h3 id={block.id} className="mt-2 scroll-mt-6 font-semibold tracking-tight">
          {block.text}
        </h3>
      );
    case "text":
      return (
        <p>
          <FormattedText text={block.text} />
        </p>
      );
    case "list": {
      const List = block.ordered ? "ol" : "ul";
      return (
        <List className={cn("flex flex-col gap-1.5 pl-5", block.ordered ? "list-decimal" : "list-disc")}>
          {block.items.map((item) => (
            <li key={item}>
              <FormattedText text={item} />
            </li>
          ))}
        </List>
      );
    }
    case "quote":
      return (
        <blockquote className="rounded-r-xl border-l-4 border-muted-foreground/40 bg-muted px-4 py-3">
          <FormattedText text={block.text} />
        </blockquote>
      );
    case "table":
      return (
        <div className="overflow-x-auto rounded-xl border">
          <table className="w-full text-sm">
            <thead className="bg-muted text-left">
              <tr>
                {block.header.map((cell) => (
                  <th key={cell} className="px-3 py-2 font-medium">
                    <FormattedText text={cell} />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row) => (
                <tr key={row.join("|")} className="border-t align-top">
                  {row.map((cell, index) => (
                    <td key={index} className="px-3 py-2">
                      <FormattedText text={cell} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
  }
}
