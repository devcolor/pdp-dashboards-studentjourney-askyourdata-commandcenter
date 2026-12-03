import { Monoton } from "next/font/google";

import { brand } from "@/content/brand";
import { cn } from "@/lib/utils";

/** Monoton draws each letter in parallel lines, like strands, to echo the braid. */
const monoton = Monoton({ subsets: ["latin"], weight: "400" });

/** The BRAID wordmark, in its own letters, or another name in them (`text`, e.g. Askme). Size and color it with `className`. */
export function Wordmark({ text = brand.name, className }: { text?: string; className?: string }) {
  return <span className={cn(monoton.className, "uppercase", className)}>{text}</span>;
}
