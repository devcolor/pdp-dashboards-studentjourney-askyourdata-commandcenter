"use client";

import { Construction, FlaskConical } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { PageHeader } from "@/components/page-header";
import { Pill } from "@/components/pill";
import { getSectionById, type Section, type SectionId } from "@/content/sections";
import { useCollege } from "@/hooks/use-college";
import {
  getActiveSectionTab,
  getPageLinks,
  isExperimental,
  isPageLinkActive,
  showsToolChips,
  toolTab,
} from "@/lib/sections";
import { chipClasses } from "@/lib/surfaces";

/**
 * A section page's header, for the tab that's open: in a tools section, the tool's name under the section's
 * (Analyst Workspace › SQL Playground), the same on each of its own tabs, with a chip per tool above it (not in
 * Student Journey); otherwise the section's name and description. A tab still being built says "Under construction" in place of the description.
 */
export function SectionPageHeader({ sectionId, action }: { sectionId: SectionId; action?: React.ReactNode }) {
  const section = getSectionById(sectionId);
  const pathname = usePathname();
  const tab = getActiveSectionTab(section, pathname) ?? section.tabs[0];

  const badge = tab.underConstruction ? (
    <Pill variant="solid" className="gap-1.5 px-3 py-1 text-sm">
      <Construction aria-hidden className="size-4" />
      Under construction
    </Pill>
  ) : (
    isExperimental(section, tab) && (
      <Pill variant="solid" className="gap-1.5 px-3 py-1 text-sm">
        <FlaskConical aria-hidden className="size-4" />
        Experimental
      </Pill>
    )
  );
  if (section.tabsInSidebar) {
    const header = (
      <PageHeader eyebrow={section.label} title={toolTab(section, tab).label} badge={badge} action={action} />
    );
    if (!showsToolChips(section.id)) return header;
    return (
      <div className="flex flex-col gap-5">
        <ToolChips section={section} pathname={pathname} />
        {header}
      </div>
    );
  }
  return (
    <PageHeader
      title={section.title ?? section.label}
      // A tab still being built leads with that, not with what it will be.
      description={tab.underConstruction ? undefined : section.description}
      badge={badge}
      action={action}
    />
  );
}

/**
 * Every tool in the section, the open one filled in, so moving between them doesn't need the sidebar (hidden on a
 * phone). The same links as the sidebar's; it scrolls sideways when they don't fit. Student Journey doesn't show
 * them: its items are in the left pane.
 */
function ToolChips({ section, pathname }: { section: Section; pathname: string }) {
  const { college } = useCollege();
  return (
    <nav aria-label={`${section.label} tools`} className="-mx-1 overflow-x-auto px-1">
      <ul className="flex w-max gap-1.5">
        {getPageLinks(section, college).map((link) => {
          const isCurrent = isPageLinkActive(link, pathname);
          return (
            <li key={link.id}>
              <Link href={link.href} aria-current={isCurrent ? "page" : undefined} className={chipClasses(isCurrent)}>
                <link.icon aria-hidden className="size-3.5" />
                {link.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
