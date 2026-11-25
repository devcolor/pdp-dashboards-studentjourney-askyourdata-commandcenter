import Image from "next/image";

import type { College } from "@/content/brand";
import { cn } from "@/lib/utils";

/**
 * A college's own mark, unchanged, on a white plate so it reads in both themes. A college without one gets a neutral
 * monogram on the same plate: the first letter of its name's last word (A and B for the example colleges, M for MockCollege).
 * Size it with `className`.
 */
export function CollegeLogo({ college, className }: { college: Pick<College, "name" | "logo">; className?: string }) {
  const plate = "flex size-24 shrink-0 items-center justify-center overflow-hidden rounded-2xl border bg-white p-2";
  if (!college.logo) {
    return (
      <span
        role="img"
        aria-label={`${college.name} (no logo)`}
        className={cn(plate, "font-semibold text-black", className)}
      >
        {college.name.trim().split(/\s+/).at(-1)?.charAt(0) ?? ""}
      </span>
    );
  }
  return (
    <span className={cn(plate, className)}>
      <Image
        src={college.logo.src}
        alt={college.logo.alt}
        width={college.logo.width}
        height={college.logo.height}
        className="max-h-full w-auto object-contain"
      />
    </span>
  );
}
