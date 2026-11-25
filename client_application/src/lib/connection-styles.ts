import type { ConnectionState } from "@/lib/system-status";

/*
 * Tailwind classes per connection state. The site is black and white, so state is carried by
 * shape: solid = healthy, striped = degraded, outlined = offline, grey = pending.
 */

export const statusDotClasses: Record<ConnectionState, string> = {
  healthy: "bg-foreground",
  degraded: "stripes border border-foreground text-foreground",
  offline: "border border-foreground",
  pending: "bg-muted-foreground/40 motion-safe:animate-pulse",
};
