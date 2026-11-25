"use client";

import Image from "next/image";
import { House, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useState } from "react";

import { CollegeMark } from "@/components/app-shell/college-mark";
import { Wordmark } from "@/components/braid/wordmark";
import { PulseDot } from "@/components/pulse-dot";
import { Pill } from "@/components/pill";
import { ToggleIcon } from "@/components/toggle-icon";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar";
import { brand } from "@/content/brand";
import { SANDBOX_EXAMPLES_HEADING, sandboxExamples } from "@/content/sandbox-examples";
import { type SectionGroup, sectionGroups } from "@/content/sections";
import { useAiOff } from "@/hooks/use-ai-status";
import { useCollege } from "@/hooks/use-college";
import { useHealthMonitor } from "@/hooks/use-health-monitor";
import { useAccess } from "@/hooks/use-me";
import { openPageLinks, showsGroup } from "@/lib/access";
import { env } from "@/lib/env";
import { routes } from "@/lib/routes";
import { findSectionForPath, isExperimental, isPageLinkActive, pageLinkKeepsFilters } from "@/lib/sections";
import { toSystemStatus } from "@/lib/system-status";
import { cn } from "@/lib/utils";

// The dot only needs to be roughly current, so it checks every 30 seconds.
const STATUS_DOT_INTERVAL_MS = 30_000;

/** The left navigation: Home, the groups the signed-in person can open, then the sandbox's examples. Collapses to icons with ⌘B or its edge; on a phone it slides over the page. */
export function AppSidebar() {
  const { isMobile, setOpenMobile } = useSidebar();
  // On a phone the sidebar covers the page: close it once a link is chosen.
  const closeSidebarOnMobile = () => isMobile && setOpenMobile(false);

  return (
    <Sidebar variant="floating" collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              size="lg"
              className="group-data-[collapsible=icon]:justify-center"
              tooltip={brand.name}
              aria-label={`${brand.name} home`}
              render={<Link href={routes.landing} onClick={closeSidebarOnMobile} />}
            >
              {brand.logo ? (
                // The logo artwork has a black background, so it sits in a black badge in both themes.
                <span className="flex h-8 shrink-0 items-center rounded-md bg-black px-1.5 ring-1 ring-foreground/10 group-data-[collapsible=icon]:hidden">
                  <Image
                    src={brand.logo.src}
                    alt={brand.logo.alt}
                    width={brand.logo.width}
                    height={brand.logo.height}
                    className="h-6 w-auto max-w-none"
                    loading="eager"
                  />
                </span>
              ) : (
                <span className="flex items-center gap-3 group-data-[collapsible=icon]:hidden">
                  <CollegeMark />
                  <Wordmark className="text-2xl" />
                </span>
              )}
              {/* The logo is too wide for the collapsed sidebar, so it shows a home icon instead. */}
              <House className="hidden group-data-[collapsible=icon]:block" />
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup className="pb-0">
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                className="h-10 rounded-xl"
                tooltip="Home"
                render={<Link href={routes.landing} onClick={closeSidebarOnMobile} />}
              >
                <House />
                <span>Home</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroup>

        {/* The links read the address, known only at request time on a section's page: in Suspense, the rest of the
            sidebar prerenders. They wait for who's signed in anyway. */}
        <Suspense>
          <SectionGroups onLinkChosen={closeSidebarOnMobile} />
          {env.sandboxEnabled && <SandboxExamplesGroup onLinkChosen={closeSidebarOnMobile} />}
        </Suspense>
      </SidebarContent>

      <SidebarFooter>
        <ApiConnectionStatus />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

/**
 * The links the signed-in person can open, by group; a group with none of theirs doesn't show, and none shows until
 * it's known who's signed in. Student Journey's are the chosen college's, and a link to another page of the section
 * you're in keeps its filters.
 */
function SectionGroups({ onLinkChosen }: { onLinkChosen: () => void }) {
  const pathname = usePathname();
  const currentSection = findSectionForPath(pathname);
  const { college } = useCollege();
  const access = useAccess();
  const aiOff = useAiOff();
  if (access === undefined) return null;
  return sectionGroups
    .filter((group) => showsGroup(group, college, access))
    .map((group) => (
      <SectionGroupLinks
        key={group.id}
        group={group}
        // Open on its own pages only.
        defaultOpen={group.sections.some((section) => section.id === currentSection?.id)}
        links={group.sections
          .flatMap((section) => openPageLinks(section, college, access))
          .map((link) => ({
            href: link.href,
            label: link.label,
            icon: link.icon,
            isActive: isPageLinkActive(link, pathname),
            keepsFilters: pageLinkKeepsFilters(link, pathname),
            startsGroup: link.tool?.startsGroup,
            tag: isExperimental(link.section, link.tool ?? link.section.tabs[0])
              ? "Experimental"
              : aiOff && (link.tool ?? link.section.tabs[0]).usesAi
                ? "AI off"
                : undefined,
          }))}
        onLinkChosen={onLinkChosen}
      />
    ));
}

/**
 * `keepsFilters`: following it carries the address's filters along, read when it's clicked. `tag`: a short note
 * after its name, like "AI off"; the link still opens.
 */
type NavLink = {
  href: string;
  label: string;
  icon: LucideIcon;
  isActive: boolean;
  keepsFilters?: boolean;
  tag?: string;
  /** A thin line above it, starting a group of a tools section's tools. */
  startsGroup?: boolean;
};

/**
 * A group, like Dashboards & Metrics: its name opens and closes its pages (a tools section's tools, like SQL
 * Playground, each its own link), so the sidebar stays short. A group with no pages yet shows its name with "Soon",
 * and nothing to open.
 */
function SectionGroupLinks({
  group,
  defaultOpen,
  links,
  onLinkChosen,
}: {
  group: SectionGroup;
  defaultOpen: boolean;
  links: NavLink[];
  onLinkChosen: () => void;
}) {
  if (group.sections.length === 0) {
    return (
      <SidebarGroup>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              className="h-10 rounded-xl text-muted-foreground"
              tooltip={`${group.label} (coming soon)`}
              aria-disabled
            >
              <group.icon />
              <span className="flex-1">{group.label}</span>
              <SidebarTag>Soon</SidebarTag>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarGroup>
    );
  }

  return (
    <SidebarGroup>
      <CollapsibleLinks
        id={`${group.id}-links`}
        links={links}
        defaultOpen={defaultOpen}
        onLinkChosen={onLinkChosen}
        nested
        renderHeading={(toggle) => (
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                className="h-10 justify-between rounded-xl"
                tooltip={group.label}
                render={<button type="button" {...toggle.buttonProps} />}
              >
                <group.icon />
                <span className="flex-1">{group.label}</span>
                <ToggleIcon isOpen={toggle.isOpen} />
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        )}
      />
    </SidebarGroup>
  );
}

/** The sandbox's links, under a heading that opens and closes them. Closed until asked for. */
function SandboxExamplesGroup({ onLinkChosen }: { onLinkChosen: () => void }) {
  const pathname = usePathname();
  const links = sandboxExamples.map((example) => ({ ...example, isActive: pathname === example.href }));
  return (
    <SidebarGroup>
      <CollapsibleLinks
        id="sandbox-examples-links"
        links={links}
        defaultOpen={false}
        onLinkChosen={onLinkChosen}
        renderHeading={(toggle) => (
          <SidebarGroupLabel
            className="w-full justify-between text-sm font-semibold transition-colors hover:text-sidebar-foreground"
            render={<button type="button" {...toggle.buttonProps} />}
          >
            {SANDBOX_EXAMPLES_HEADING}
            <ToggleIcon isOpen={toggle.isOpen} />
          </SidebarGroupLabel>
        )}
      />
    </SidebarGroup>
  );
}

/**
 * A heading that opens and closes a list of links. Collapsed to icons there's no heading to press, so the links'
 * icons always show.
 */
function CollapsibleLinks({
  id,
  links,
  defaultOpen,
  onLinkChosen,
  renderHeading,
  nested = false,
}: {
  id: string;
  links: NavLink[];
  defaultOpen: boolean;
  onLinkChosen: () => void;
  renderHeading: (toggle: {
    isOpen: boolean;
    buttonProps: { "aria-expanded": boolean; "aria-controls": string; onClick: () => void };
  }) => React.ReactNode;
  /** Under a group's name: the links sit indented beneath it. */
  nested?: boolean;
}) {
  const { state, isMobile } = useSidebar();
  const router = useRouter();
  const [openedByUser, setOpenedByUser] = useState<boolean | null>(null);

  // The address is read on the click, not while rendering: the shell is shared by every page and renders ahead of
  // time, before any address is known.
  function follow(link: NavLink, event: React.MouseEvent) {
    const search = window.location.search;
    const plainClick = event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
    if (link.keepsFilters && search && plainClick) {
      event.preventDefault();
      router.push(`${link.href}${search}`);
    }
    onLinkChosen();
  }
  const isOpen = openedByUser ?? defaultOpen;
  const showsLinks = isOpen || (state === "collapsed" && !isMobile);

  return (
    <>
      {renderHeading({
        isOpen,
        buttonProps: { "aria-expanded": isOpen, "aria-controls": id, onClick: () => setOpenedByUser(!isOpen) },
      })}
      {showsLinks && (
        <SidebarMenu id={id} className={cn("gap-1", nested && "mt-1 pl-3 group-data-[collapsible=icon]:pl-0")}>
          {links.map((link) => (
            <SidebarMenuItem
              key={link.href}
              className={cn(
                link.startsGroup && "mt-1 border-t border-sidebar-border pt-2 group-data-[collapsible=icon]:border-t-0",
              )}
            >
              <SidebarMenuButton
                className="h-10 rounded-xl"
                isActive={link.isActive}
                tooltip={link.tag ? `${link.label} (${link.tag})` : link.label}
                render={<Link href={link.href} onClick={(event) => follow(link, event)} />}
              >
                <link.icon />
                <span className="flex-1">{link.label}</span>
                {link.tag && <SidebarTag>{link.tag}</SidebarTag>}
              </SidebarMenuButton>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      )}
    </>
  );
}

/** A short note after a link's name in the sidebar: "Soon", "AI off", "Experimental". */
function SidebarTag({ children }: { children: React.ReactNode }) {
  return <Pill className="shrink-0 px-1.5 text-[0.65rem]">{children}</Pill>;
}

/** "All systems connected", from polling the server's /health. */
function ApiConnectionStatus() {
  const { latest } = useHealthMonitor({
    intervalMs: STATUS_DOT_INTERVAL_MS,
    historySize: 1,
  });
  const systemStatus = toSystemStatus(latest);
  return (
    <div className="flex items-center gap-2.5 px-2 py-1.5 text-xs text-muted-foreground" title={systemStatus.label}>
      <PulseDot state={systemStatus.overall} className="ml-0.75" />
      <span className="truncate group-data-[collapsible=icon]:hidden">{systemStatus.label}</span>
    </div>
  );
}
