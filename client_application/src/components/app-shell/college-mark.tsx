"use client";

import { CollegeLogo } from "@/components/college-logo";
import { brand, type College } from "@/content/brand";
import { getCollege } from "@/content/colleges";
import { useCollege } from "@/hooks/use-college";
import { cn } from "@/lib/utils";

/**
 * The chosen college's mark, in the sidebar and beside the college selector. A college without a logo, such as
 * MockCollege, gets a monogram on the same white tile.
 */
export function CollegeMark({ className }: { className?: string }) {
  const { college } = useCollege();
  // Until the remembered choice is read, a placeholder of the same size, so the top bar doesn't shift.
  if (college === null) return <div aria-hidden className={cn("size-8 shrink-0", className)} />;

  const partner: Pick<College, "name" | "logo"> = brand.credits.colleges.find((each) => each.code === college) ?? {
    name: getCollege(college).name,
  };
  return (
    <CollegeLogo
      college={partner}
      className={cn("size-8 rounded-md", partner.logo ? "p-0.5" : "p-0 text-sm", className)}
    />
  );
}
