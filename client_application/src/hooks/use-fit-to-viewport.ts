"use client";

import { useEffect, useRef, useState } from "react";

/** Room left under the element, so it never reaches the window's bottom edge. */
const BOTTOM_GAP_PX = 16;

/**
 * A ref and a max height that keep an element's bottom inside the window, wherever it starts and however
 * the page scrolls. Its content scrolls inside it when there's more than fits.
 */
export function useFitToViewport<Element extends HTMLElement>() {
  const elementRef = useRef<Element>(null);
  const [maxHeight, setMaxHeight] = useState<number>();

  useEffect(() => {
    function measureAvailableHeight() {
      const top = elementRef.current?.getBoundingClientRect().top;
      if (top !== undefined) setMaxHeight(Math.max(window.innerHeight - top - BOTTOM_GAP_PX, 0));
    }
    measureAvailableHeight();
    // Capture scrolls from any scrolling area, such as the app frame's main panel.
    window.addEventListener("scroll", measureAvailableHeight, { capture: true, passive: true });
    window.addEventListener("resize", measureAvailableHeight);
    return () => {
      window.removeEventListener("scroll", measureAvailableHeight, { capture: true });
      window.removeEventListener("resize", measureAvailableHeight);
    };
  }, []);

  return { elementRef, maxHeight };
}
