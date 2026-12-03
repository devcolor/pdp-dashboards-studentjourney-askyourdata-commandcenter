/**
 * Small per-browser conveniences (saved answers, the Ask panel's width). Storage can be blocked or full,
 * so every read and write falls back quietly: the app works the same, it just forgets on reload.
 */

export function readLocalStorage<Value>(key: string, fallback: Value): Value {
  try {
    const raw = window.localStorage.getItem(key);
    return raw === null ? fallback : (JSON.parse(raw) as Value);
  } catch {
    return fallback;
  }
}

export function writeLocalStorage(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage unavailable: keep going without it.
  }
}
