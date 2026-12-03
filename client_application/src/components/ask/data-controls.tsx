"use client";

import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { getCollege } from "@/content/colleges";
import { useAsk } from "@/hooks/use-ask";

/** Which college saved insights answer for: the one chosen in the college selector. */
export function SavedCollegeNote() {
  const { college } = useAsk();
  return <ChosenCollegeNote lead="Saved insights for" collegeName={getCollege(college).name} />;
}
