/** Search the way every search box here does: each word typed has to appear somewhere, in any order, any case. */

/** The words in what someone typed, lowercased. No words means everything matches. */
export function searchWords(query: string): string[] {
  return query.toLowerCase().split(/\s+/).filter(Boolean);
}

/** Whether every word appears in the text. */
export function matchesWords(text: string, words: string[]): boolean {
  const lower = text.toLowerCase();
  return words.every((word) => lower.includes(word));
}
