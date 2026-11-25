"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError } from "@/lib/api-client";
import { describeError } from "@/lib/errors";

export type Resource<T> =
  | { status: "loading" }
  | { status: "success"; data: T }
  /** `httpStatus` is the API's answer, like 404, when it gave one. */
  | { status: "error"; message: string; httpStatus?: number };

/**
 * Load one API resource from the browser and track loading / success / error.
 * `retry` loads it again, e.g. from an error state's "Try again" button; `refresh` does too, without showing
 * loading; `setData` shows what a change returned.
 */
export function useApiResource<T>(loadResource: () => Promise<T>) {
  const [resource, setResource] = useState<Resource<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    loadResource()
      .then((data) => !cancelled && setResource({ status: "success", data }))
      .catch(
        (error: unknown) =>
          !cancelled &&
          setResource({
            status: "error",
            message: describeError(error),
            httpStatus: error instanceof ApiError ? error.status : undefined,
          }),
      );
    return () => {
      cancelled = true;
    };
  }, [loadResource, attempt]);

  const retry = useCallback(() => {
    setResource({ status: "loading" });
    setAttempt((previousAttempt) => previousAttempt + 1);
  }, []);

  /** Loads it again, keeping what's shown until the answer comes: after a change elsewhere on the page. */
  const refresh = useCallback(() => setAttempt((previousAttempt) => previousAttempt + 1), []);

  /** Shows what a change returned, without asking again. */
  const setData = useCallback((data: T) => setResource({ status: "success", data }), []);

  return { resource, retry, refresh, setData };
}
