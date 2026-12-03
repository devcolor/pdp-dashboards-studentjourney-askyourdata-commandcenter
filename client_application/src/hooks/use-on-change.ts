"use client";

import { useState } from "react";

/**
 * Runs `onChange` while rendering whenever `value` differs from what it was, starting from `initial`, and says whether
 * it ran. For state that follows something like a link: Next keeps a page as it was while you're elsewhere, so a new
 * link must be read whenever it arrives, not only on the first visit. `onChange` may set this component's state.
 */
export function useOnChange<T>(value: T, onChange: (value: T) => void, initial: T): boolean {
  const [seen, setSeen] = useState(initial);
  if (Object.is(value, seen)) return false;
  setSeen(value);
  onChange(value);
  return true;
}
