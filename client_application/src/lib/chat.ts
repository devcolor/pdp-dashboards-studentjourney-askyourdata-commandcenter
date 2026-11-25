/** Small helpers shared by the Ask composers. */

/** Enter sends; Shift+Enter starts a new line; Enter while composing (e.g. Japanese input) doesn't send. */
export function isSubmitKeyPress(event: { key: string; shiftKey: boolean; isComposing: boolean }): boolean {
  return event.key === "Enter" && !event.shiftKey && !event.isComposing;
}
