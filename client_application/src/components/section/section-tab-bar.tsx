"use client";

import { usePathname, useSearchParams } from "next/navigation";

import { TabBar } from "@/components/tab-bar";
import { getSectionById, type SectionId } from "@/content/sections";
import { useChosenCollege } from "@/hooks/use-college";
import { toQuerySuffix } from "@/lib/filters";
import { buildSectionTabBarItems } from "@/lib/sections";

/** A section's tabs. Each link keeps the current query, so the filters carry over to the next tab. */
export function SectionTabBar({ sectionId }: { sectionId: SectionId }) {
  const section = getSectionById(sectionId);
  const college = useChosenCollege();
  const items = buildSectionTabBarItems(section, usePathname(), toQuerySuffix(useSearchParams().toString()), college);
  if (items.length < 2) return null;
  return <TabBar label={`${section.label} tabs`} items={items} />;
}
