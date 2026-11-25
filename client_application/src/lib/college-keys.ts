/**
 * Each college's anonymizing key, kept in this browser so every file it sends is hashed the same way
 * and still joins. Made the first time a college uploads real IDs, without asking anything. Never sent
 * anywhere: the key stays with the college, so nobody else can test guessed IDs against its hashes.
 *
 * Kept in localStorage, one key per college; where the browser won't keep it (a private window), in
 * memory until the page closes.
 */
import { newKeyText } from "@/lib/anonymize";

const STORAGE_PREFIX = "pdp.collegeKey.";
/**
 * The generated colleges' demo keys: their Student_GUIDs are their made-up student numbers (e.g. 2023004)
 * anonymized with these, so a demo file of student numbers matches all the way through. The same keys as
 * DEMO_COLLEGE_KEYS in server_application/app/mock_data/pdp_files.py. Demo only: a real college's key is
 * made here and never shipped in code.
 */
const DEMO_COLLEGE_KEYS: Record<string, string> = {
  example_b: "demo-key-example_b",
  example_a: "demo-key-example_a",
};
const memoryKeys = new Map<string, string>();

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

/** The college's key, made and kept now if it has none yet. */
export function ensureCollegeKey(college: string): string {
  const demoKey = DEMO_COLLEGE_KEYS[college];
  if (demoKey) return demoKey;
  try {
    const saved = storage()?.getItem(STORAGE_PREFIX + college) ?? memoryKeys.get(college);
    if (saved) return saved;
  } catch {
    // Unreadable storage: fall through to memory.
  }
  const key = memoryKeys.get(college) ?? newKeyText();
  memoryKeys.set(college, key);
  try {
    storage()?.setItem(STORAGE_PREFIX + college, key);
  } catch {
    // Kept in memory only.
  }
  return key;
}
