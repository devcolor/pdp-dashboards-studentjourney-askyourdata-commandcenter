"use client";

import { useCallback, useState } from "react";

import { type ActivityPeriod, activityPeriods, findReference } from "@/content/activity";
import { useApiResource } from "@/hooks/use-api-resource";
import { type ActivityGroup, fetchActivity } from "@/services/command-center";

const PAGE_SIZE = 25;
const HOUR_MS = 60 * 60 * 1000;

/**
 * Command Center › Usage & Activity's log: one page from the server, for the group and period picked, or only the rows
 * about the Reference an error message gave, whatever else is picked. Changing any of them goes back to the first
 * page. `refresh` loads it again quietly, after a change elsewhere on the page.
 */
export function useActivity() {
  const [group, setGroup] = useState<ActivityGroup | null>(null);
  const [period, setPeriod] = useState<ActivityPeriod>("all");
  const [referenceText, setReferenceText] = useState("");
  const [page, setPage] = useState(1);
  const reference = findReference(referenceText);

  const load = useCallback(() => {
    if (reference) return fetchActivity({ reference, page, pageSize: PAGE_SIZE });
    const hours = activityPeriods.find((each) => each.id === period)?.hours ?? null;
    // From now, each time it loads, so "Last 24 hours" stays the last 24 hours.
    const since = hours === null ? null : new Date(Date.now() - hours * HOUR_MS);
    return fetchActivity({ group, since, page, pageSize: PAGE_SIZE });
  }, [group, period, reference, page]);
  const { resource, retry, refresh } = useApiResource(load);

  const changeGroup = useCallback((next: ActivityGroup | null) => {
    setGroup(next);
    setPage(1);
  }, []);
  const changePeriod = useCallback((next: ActivityPeriod) => {
    setPeriod(next);
    setPage(1);
  }, []);
  const changeReferenceText = useCallback((next: string) => {
    setReferenceText(next);
    setPage(1);
  }, []);

  return {
    resource,
    retry,
    refresh,
    group,
    setGroup: changeGroup,
    period,
    setPeriod: changePeriod,
    referenceText,
    setReferenceText: changeReferenceText,
    reference,
    page,
    setPage,
  };
}
