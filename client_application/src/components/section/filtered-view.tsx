import { SearchX } from "lucide-react";

import { EmptyState } from "@/components/empty-state";

/** In place of a dashboard when no student matches the applied filters. */
export function NoMatchingStudents() {
  return (
    <EmptyState
      icon={SearchX}
      title="No students match these filters"
      description="Try removing a filter, or choose All for one of them."
    />
  );
}
