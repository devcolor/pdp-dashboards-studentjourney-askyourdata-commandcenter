import { useMediaQuery } from "@/hooks/use-media-query";

// Below Tailwind's `lg`: phones and tablets get the sidebar as a slide-over, so the page keeps its full width.
const MOBILE_BREAKPOINT = 1024;

/** Whether the screen is phone- or tablet-sized. The server renders the desktop layout. */
export function useIsMobile() {
  return useMediaQuery(`(max-width: ${MOBILE_BREAKPOINT - 1}px)`, false);
}
