/**
 * The name of whoever uploads from this browser, asked once and stored with each upload as "uploaded by"
 * (the server has no sign-in yet). Kept in localStorage; where the browser won't keep it (a private window),
 * in memory until the page closes.
 */

const STORAGE_KEY = "pdp.uploaderName";
let memoryName: string | null = null;

/** The longest name the server keeps. */
export const UPLOADER_NAME_MAX = 255;

export function readUploaderName(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY) ?? memoryName;
  } catch {
    return memoryName;
  }
}

export function saveUploaderName(name: string): void {
  memoryName = name;
  try {
    window.localStorage.setItem(STORAGE_KEY, name);
  } catch {
    // Unwritable storage: the name lasts until the page closes.
  }
}
