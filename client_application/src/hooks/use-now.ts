"use client";

import { useEffect, useState } from "react";

/** The time now, every second: for a timer that counts up while something runs. */
export function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return now;
}
