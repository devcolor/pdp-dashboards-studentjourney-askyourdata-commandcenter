"use client";

import { useCallback, useEffect, useState } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import { fetchPeople, type Person, type PersonStatus } from "@/services/command-center";

const PAGE_SIZE = 25;
/** How long typing pauses before the search asks the server. */
const SETTLE_MS = 300;

/**
 * Command Center › People's list: one page from the server, for what's typed in the search and the status picked.
 * Searching or filtering goes back to the first page. `reload` asks again, after a change or an error; `showPerson`
 * shows one person as a change returned them.
 */
export function usePeople() {
  const [search, setSearch] = useState("");
  const [settledSearch, setSettledSearch] = useState("");
  const [status, setStatus] = useState<PersonStatus | null>(null);
  const [page, setPage] = useState(1);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSettledSearch(search);
      setPage(1);
    }, SETTLE_MS);
    return () => clearTimeout(timer);
  }, [search]);

  const load = useCallback(
    () => fetchPeople({ search: settledSearch, status, page, pageSize: PAGE_SIZE }),
    [settledSearch, status, page],
  );
  const { resource, retry, setData } = useApiResource(load);

  /** Shows a person as a change returned them, without loading the page again. */
  const showPerson = useCallback(
    (person: Person) => {
      if (resource.status !== "success") return;
      const { people } = resource.data;
      setData({ ...resource.data, people: people.map((each) => (each.id === person.id ? person : each)) });
    },
    [resource, setData],
  );

  const changeStatus = useCallback((next: PersonStatus | null) => {
    setStatus(next);
    setPage(1);
  }, []);

  return { resource, reload: retry, showPerson, search, setSearch, status, setStatus: changeStatus, page, setPage };
}
