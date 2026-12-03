"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import { fetchAiStatus } from "@/services/ai-status";

/**
 * Whether AI is off for the college: true only once the server says so, never while it's unknown. Asked again on
 * each page change, so turning AI on in Command Center shows on the next page.
 */
export function useAiOff(): boolean {
  const pathname = usePathname();
  const { resource, refresh } = useApiResource(fetchAiStatus);
  const shownPath = useRef(pathname);
  useEffect(() => {
    if (pathname === shownPath.current) return;
    shownPath.current = pathname;
    refresh();
  }, [pathname, refresh]);
  return resource.status === "success" && !resource.data.ai_enabled;
}
