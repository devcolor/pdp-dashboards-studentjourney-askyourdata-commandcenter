"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Lock } from "lucide-react";

import { EmptyState } from "@/components/empty-state";
import { PageContainer } from "@/components/page-container";
import { buttonVariants } from "@/components/ui/button";
import { getSectionById, type SectionId } from "@/content/sections";
import { useMe } from "@/hooks/use-me";
import { accessFor, canOpenTab } from "@/lib/access";
import { routes } from "@/lib/routes";
import { getActiveSectionTab, toolTab } from "@/lib/sections";
import { signInPathFor } from "@/lib/sign-in";
import { aiFeatureLabels, aiFeatures, roleLabels } from "@/services/command-center";

/**
 * A section's page, or why it isn't here: its tab needs what the signed-in person's roles don't give (or Askme with
 * AI, which they don't have). The sidebar links only to what they can open, so this is for an address
 * typed or followed from elsewhere. Until it's known who's signed in, `fallback`, so nothing of the page shows first.
 */
export function RequirePermission({
  sectionId,
  fallback,
  children,
}: {
  sectionId: SectionId;
  fallback: ReactNode;
  children: ReactNode;
}) {
  const section = getSectionById(sectionId);
  const pathname = usePathname();
  const tab = getActiveSectionTab(section, pathname);
  const meState = useMe();

  if (meState.status === "loading") return fallback;
  // An address with no such tab is the page's own 404.
  if (!tab) return children;
  if (meState.status === "signed-in" && canOpenTab(section, tab, accessFor(meState.me))) return children;

  const pageName = section.tabsInSidebar ? toolTab(section, tab).label : section.label;
  if (meState.status === "signed-out")
    return (
      <PageContainer>
        <EmptyState icon={Lock} title={`Sign in to see ${pageName}`}>
          <Link href={signInPathFor(pathname)} className={buttonVariants({ variant: "outline", size: "sm" })}>
            Sign in
          </Link>
        </EmptyState>
      </PageContainer>
    );

  const { roles } = meState.me;
  const needs = [section.needs, tab.needs];
  const aiFeature = aiFeatures.find((feature) => needs.includes(feature));
  const why = aiFeature
    ? `${aiFeatureLabels[aiFeature]} isn't on for you. A SuperAdmin decides who has it, in Command Center › AI Settings.`
    : `${pageName} isn't part of your ${roles.map((role) => roleLabels[role]).join(" and ")} ` +
      `${roles.length === 1 ? "role" : "roles"}. ` +
      "A SuperAdmin can change your roles in Command Center › People Directory.";
  return (
    <PageContainer>
      <EmptyState icon={Lock} title="You don't have access" description={why}>
        <Link href={routes.landing} className={buttonVariants({ variant: "outline", size: "sm" })}>
          Back to Home
        </Link>
      </EmptyState>
    </PageContainer>
  );
}
