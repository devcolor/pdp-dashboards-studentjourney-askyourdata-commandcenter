/** Run an async task and report how long it took, in whole milliseconds. */
export async function measureDuration<T>(task: () => Promise<T>): Promise<{ result: T; durationMs: number }> {
  const startedAt = performance.now();
  const result = await task();
  return { result, durationMs: Math.round(performance.now() - startedAt) };
}

/** "0:42", "1:05": minutes and seconds. */
export function formatElapsed(milliseconds: number): string {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
