"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { type Access, accessFor } from "@/lib/access";
import { ApiError } from "@/lib/api-client";
import { forgetAskedQuestions } from "@/lib/asked-questions";
import { fetchMe, type Me, signOut } from "@/services/auth";

/** Who's signed in, as far as the page knows. The server decides what they can do; this is for showing it. */
type MeStatus = { status: "loading" } | { status: "signed-out" } | { status: "signed-in"; me: Me };

type MeState = MeStatus & {
  /** End the session, forget what this browser kept for them, and tell the page. */
  signOut: () => Promise<void>;
};

export const MeContext = createContext<MeState | null>(null);

/** Who's signed in, for anything inside the app shell. */
export function useMe(): MeState {
  const meState = useContext(MeContext);
  if (!meState) throw new Error("useMe must be used inside MeProvider.");
  return meState;
}

/**
 * What the signed-in person can open (lib/access.ts): undefined until it's known who's signed in, null when nobody
 * is. The sidebar and Home wait for it, so links don't appear one group at a time and Home picks the right start page.
 */
export function useAccess(): Access | null | undefined {
  const meState = useMe();
  const me = meState.status === "signed-in" ? meState.me : null;
  const access = useMemo(() => (me ? accessFor(me) : null), [me]);
  return meState.status === "loading" ? undefined : access;
}

/**
 * Asks the API who's signed in, once. Any answer but the person (401, or the API out of reach) shows as signed out;
 * a 401 also sends the browser to /sign-in (lib/api-client.ts), since the API needs a session for everything but its
 * public endpoints.
 */
export function useMeState(): MeState {
  const [meStatus, setMeStatus] = useState<MeStatus>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    fetchMe()
      .then((me) => !cancelled && setMeStatus({ status: "signed-in", me }))
      .catch((error: unknown) => {
        if (cancelled) return;
        if (!(error instanceof ApiError && error.status === 401)) console.warn("Couldn't ask who's signed in.", error);
        setMeStatus({ status: "signed-out" });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const endSession = useCallback(async () => {
    await signOut();
    forgetAskedQuestions();
    setMeStatus({ status: "signed-out" });
  }, []);

  return useMemo(() => ({ ...meStatus, signOut: endSession }), [meStatus, endSession]);
}
