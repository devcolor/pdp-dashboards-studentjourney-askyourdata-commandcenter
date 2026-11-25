/**
 * Ask's asked questions, kept in this browser: the questions only, never their numbers, so reopening one asks the
 * server again. Forgotten when someone signs in or out, since they belong to whoever asked them. A tiny store React reads with useSyncExternalStore, so the server render (none yet) and the browser's
 * stored questions never clash during hydration.
 */

import type { AskedQuestion } from "@/lib/ask";
import { readLocalStorage, writeLocalStorage } from "@/lib/local-store";

const STORAGE_KEY = "pdp.ask.questions";

/** What the server renders: nothing asked yet. One shared array, so React sees a stable snapshot. */
export const NO_QUESTIONS: AskedQuestion[] = [];

const listeners = new Set<() => void>();
let cache: AskedQuestion[] | null = null;

export function getAskedQuestions(): AskedQuestion[] {
  cache ??= readLocalStorage<AskedQuestion[]>(STORAGE_KEY, NO_QUESTIONS);
  return cache;
}

/** Newest first. */
export function rememberQuestion({ id, question, college, askedAt }: AskedQuestion): void {
  const rest = getAskedQuestions().filter((item) => item.id !== id);
  cache = [{ id, question, college, askedAt }, ...rest];
  writeLocalStorage(STORAGE_KEY, cache);
  for (const listener of listeners) listener();
}

/** Forget them all: when someone signs in or out, so the next person on this browser doesn't see them. */
export function forgetAskedQuestions(): void {
  cache = NO_QUESTIONS;
  writeLocalStorage(STORAGE_KEY, NO_QUESTIONS);
  for (const listener of listeners) listener();
}

export function subscribeToAskedQuestions(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
