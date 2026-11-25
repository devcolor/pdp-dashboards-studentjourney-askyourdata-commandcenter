"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Fragment, useState } from "react";
import { LogOut, PanelRight } from "lucide-react";

import { CollegeMark } from "@/components/app-shell/college-mark";
import { CollegeSelector } from "@/components/app-shell/college-selector";
import { Wordmark } from "@/components/braid/wordmark";
import { ThemeToggle } from "@/components/theme-toggle";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Button, buttonVariants } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { SidebarTrigger, useSidebar } from "@/components/ui/sidebar";
import { useChatPanel } from "@/hooks/use-chat-panel";
import { useInBrowser } from "@/hooks/use-in-browser";
import { useMe } from "@/hooks/use-me";
import { routes } from "@/lib/routes";
import { getBreadcrumbsForPath } from "@/lib/sections";
import { signInPathFor } from "@/lib/sign-in";
import { cn } from "@/lib/utils";

/**
 * Above the page: the sidebar toggle and breadcrumb on the left; the BRAID wordmark, the chosen college's mark and
 * selector, the Ask panel toggle, the theme toggle and who's signed in on the right.
 */
export function AppTopbar() {
  const { isChatPanelOpen, toggleChatPanel } = useChatPanel();
  // The open sidebar already shows the wordmark at its top, so the bar shows it only while the sidebar is hidden,
  // and only on wide screens, where the breadcrumb still has room.
  const { open: isSidebarOpen, isMobile } = useSidebar();
  const sidebarShowsWordmark = isSidebarOpen && !isMobile;

  return (
    <header className="flex h-14 shrink-0 items-center gap-2 border-b px-3 sm:px-4">
      <SidebarTrigger aria-label="Toggle sidebar (⌘B)" title="Toggle sidebar (⌘B)" />
      <Separator orientation="vertical" className="mr-1 data-vertical:h-4 data-vertical:self-center" />

      <PageBreadcrumb />

      <div className="ml-auto flex items-center gap-1">
        {!sidebarShowsWordmark && <Wordmark className="mr-3 hidden text-xl text-foreground/70 xl:inline" />}
        <CollegeMark />
        <CollegeSelector />
        <Button
          variant="ghost"
          size="icon"
          aria-label="Toggle Askme panel (⌘J)"
          title="Toggle Askme panel (⌘J)"
          aria-pressed={isChatPanelOpen}
          onClick={toggleChatPanel}
        >
          <PanelRight />
        </Button>
        <ThemeToggle />
        <Account />
      </div>
    </header>
  );
}

/**
 * Where this page sits, from the address: the section, then its page; on small screens only the page. Read in the
 * browser only: a section's address is known only at request time, and here <Suspense> doesn't keep that from
 * blocking the prerendered top bar.
 */
function PageBreadcrumb() {
  return useInBrowser() ? <Crumbs /> : null;
}

function Crumbs() {
  const breadcrumbs = getBreadcrumbsForPath(usePathname());
  return (
    <Breadcrumb className="min-w-0">
      <BreadcrumbList className="flex-nowrap">
        {breadcrumbs.map((breadcrumb, index) => {
          const isCurrentPage = index === breadcrumbs.length - 1;
          return (
            <Fragment key={breadcrumb.label}>
              {/* On small screens only the current page shows. */}
              <BreadcrumbItem className={cn("min-w-0", !isCurrentPage && "hidden md:inline-flex")}>
                {isCurrentPage || !breadcrumb.href ? (
                  <BreadcrumbPage className="truncate">{breadcrumb.label}</BreadcrumbPage>
                ) : (
                  <BreadcrumbLink className="truncate" render={<Link href={breadcrumb.href} />}>
                    {breadcrumb.label}
                  </BreadcrumbLink>
                )}
              </BreadcrumbItem>
              {!isCurrentPage && <BreadcrumbSeparator className="hidden md:inline-flex" />}
            </Fragment>
          );
        })}
      </BreadcrumbList>
    </Breadcrumb>
  );
}

/** Sign in, coming back to this page. Only once it's known nobody is signed in, never while prerendering. */
function SignInLink() {
  return (
    <Link href={signInPathFor(usePathname())} className={buttonVariants({ variant: "ghost", size: "sm" })}>
      Sign in
    </Link>
  );
}

/**
 * Who's signed in, and Sign out; or, signed out, a way to sign in that comes back to this page. Signing out loads
 * /sign-in afresh, so nothing the shell holds (Ask's open conversation) stays in the browser for the next person.
 */
function Account() {
  const meState = useMe();
  const [busy, setBusy] = useState(false);

  if (meState.status === "loading") return null;
  if (meState.status === "signed-out") return <SignInLink />;

  async function signOutHere() {
    setBusy(true);
    try {
      await meState.signOut();
      // A full page load, not router.replace: Next.js keeps the pages it leaves alive but hidden (React Activity), so
      // this person's pages would stay in the browser, and /sign-in would come back as it was last left: "Signing in…".
      window.location.replace(`${routes.signIn}?signed_out=1`);
    } catch (error) {
      console.warn("Signing out didn't work.", error);
      setBusy(false);
    }
  }

  return (
    <>
      <span className="hidden max-w-40 truncate px-1 text-sm text-muted-foreground lg:inline" title={meState.me.email}>
        {meState.me.name}
      </span>
      <Button variant="ghost" size="icon" aria-label="Sign out" title="Sign out" disabled={busy} onClick={signOutHere}>
        <LogOut />
      </Button>
    </>
  );
}
