/**
 * Keep user-facing copy provider-neutral. Backend may still call Claude server-side;
 * never surface Claude, Anthropic, or model IDs in UI, a11y, or error text.
 */

const PROVIDER_NAME_PATTERN =
  /\b(?:anthropic|claude(?:[-\s]?[\w.]+)?|openai|gpt-?\d*(?:[.-]\w+)*|opus(?:[-\s]?\d+(?:\.\d+)*)?|sonnet(?:[-\s]?\d+(?:\.\d+)*)?|haiku(?:[-\s]?\d+(?:\.\d+)*)?)\b/gi;

/** Replace provider/model tokens with "AI" and tidy leftover phrasing. */
export function sanitizeProviderText(
  input: string | null | undefined,
  fallback = "AI assistance is unavailable.",
): string {
  if (input == null) return fallback;
  const raw = String(input);
  if (!raw.trim()) return fallback;
  let text = raw.replace(PROVIDER_NAME_PATTERN, "AI");
  // Common leftovers after substitution.
  text = text
    .replace(/\bAI\s*(?:AI\s*)+/g, "AI ")
    .replace(/\bAI\s+model\b/gi, "AI")
    .replace(/\bAI\s+API\b/gi, "AI service")
    .replace(/\s{2,}/g, " ")
    .replace(/\s+([.,;:!?])/g, "$1")
    .trim();
  return text || fallback;
}
