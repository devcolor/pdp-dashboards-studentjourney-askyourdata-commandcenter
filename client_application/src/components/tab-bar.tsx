import Link from "next/link";

import type { TabBarItem } from "@/lib/navigation-items";
import { cn } from "@/lib/utils";

/** The rounded track the tabs sit in, shared with SegmentedControl. */
export const tabTrackClassName = "inline-flex min-w-max gap-1 rounded-xl bg-muted p-1";

/** One tab in the track: the selected one raised. */
export function tabClassName(isActive: boolean): string {
  return cn(
    "block rounded-lg px-3 py-1.5 text-sm whitespace-nowrap transition-colors",
    isActive
      ? "bg-background text-foreground shadow-sm ring-1 ring-border dark:bg-input/50 font-medium"
      : "text-muted-foreground hover:text-foreground hover:bg-input/30",
  );
}

/**
 * Tabs as links in a rounded track, the selected one raised. Each tab has its own address, so the back button,
 * bookmarks and shared links all work. Scrolls sideways when there isn't room.
 */
export function TabBar({ items, label }: { items: TabBarItem[]; label: string }) {
  return (
    <nav aria-label={label} className="-mx-4 overflow-x-auto px-4 @xl:mx-0 @xl:px-0">
      <ul className={tabTrackClassName}>
        {items.map((item) => (
          <li key={item.id}>
            <Link
              href={item.href}
              scroll={false}
              aria-current={item.isActive ? "page" : undefined}
              className={tabClassName(Boolean(item.isActive))}
            >
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
