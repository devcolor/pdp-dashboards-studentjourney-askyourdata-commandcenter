"use client";

import type { ReactNode } from "react";
import Link from "next/link";

import { getCollege } from "@/content/colleges";
import { getSectionById, type SectionId, type SectionTab } from "@/content/sections";
import { useChosenCollege } from "@/hooks/use-college";
import { tabAtCollege } from "@/lib/sections";

/**
 * A tab that belongs to some colleges only shows while one of them is chosen. Opened by its address while another
 * college is chosen, it shows nothing of the view: only whose view it is, and the way back.
 */
export function CollegeTabGuard({
  sectionId,
  tab,
  children,
}: {
  sectionId: SectionId;
  tab: SectionTab;
  children: ReactNode;
}) {
  const section = getSectionById(sectionId);
  const college = useChosenCollege();
  if (!section.readsChosenCollege || !tab.colleges) return children;
  // Until the chosen college is known, nothing: the view mustn't flash for the wrong college.
  if (college === null) return null;
  const atCollege = tabAtCollege(tab, college);
  if (atCollege.status === "show") return children;
  return (
    <p role="status" className="rounded-xl border bg-card p-4 text-sm">
      {tab.label} is {possessive(atCollege.collegeNames.join(" and "))} view, and {getCollege(college).name} is chosen.{" "}
      <Link href={section.href} className="underline underline-offset-4">
        Back to {section.tabs[0].label}
      </Link>
    </p>
  );
}

/** "Example College A's", but a name ending in s, such as "Students", takes the apostrophe alone: "Students'". */
function possessive(name: string): string {
  return name.endsWith("s") ? `${name}'` : `${name}'s`;
}
