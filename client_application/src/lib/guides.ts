/**
 * The Knowledge Library's "How to use Braid" guides (content/guides.ts): Markdown files in docs/guides/, read on the
 * server and turned into blocks the page lays out. Only what the guides use is read (a title, ## and ### headings,
 * paragraphs, bulleted and numbered lists, tables and quotes), and text stays text: **bold** and *italic* are shown by FormattedText, never
 * as HTML. Server only: it reads the repo's files, which is fine for the sandbox (development only).
 */

import { readFile } from "node:fs/promises";
import path from "node:path";

import { GUIDES, type GuideInfo } from "@/content/guides";

export type GuideBlock =
  | { type: "heading"; level: 2 | 3; text: string; id: string }
  | { type: "text"; text: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "table"; header: string[]; rows: string[][] }
  | { type: "quote"; text: string };

export type Guide = GuideInfo & { title: string; blocks: GuideBlock[] };

const GUIDES_DIR = path.join(process.cwd(), "..", "docs", "guides");

/** Read on every request, so an edit to the file shows on the next reload. Null for a slug that isn't a guide. */
export async function loadGuide(slug: string): Promise<Guide | null> {
  const info = GUIDES.find((guide) => guide.slug === slug);
  return info ? readGuide(info) : null;
}

/** Every guide with its title, for the Library's list. */
export function loadGuides(): Promise<Guide[]> {
  return Promise.all(GUIDES.map(readGuide));
}

async function readGuide(info: GuideInfo): Promise<Guide> {
  return { ...info, ...parseGuide(await readFile(path.join(GUIDES_DIR, info.file), "utf8")) };
}

/** "2. Read the answer" → "read-the-answer": the id a heading's link points to. */
export function headingId(text: string): string {
  return text
    .toLowerCase()
    .replace(/[*"“”']/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-*\d*-*|-+$/g, "");
}

/** "- " starts a bulleted item; "1. " a numbered one. */
const LIST_ITEM = /^(- |\d+\. )/;

const cells = (line: string) =>
  line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((cell) => cell.trim());

/** A guide's title (its # heading) and blocks. A line that wraps continues its paragraph, list item or quote. */
export function parseGuide(markdown: string): { title: string; blocks: GuideBlock[] } {
  let title = "";
  const blocks: GuideBlock[] = [];
  const last = () => blocks.at(-1);
  let open = false; // whether the next line can continue the last block

  for (const raw of markdown.split("\n")) {
    const line = raw.trimEnd();
    const block = last();
    if (line.trim() === "") {
      open = false;
    } else if (line.startsWith("# ")) {
      title = line.slice(2).trim();
      open = false;
    } else if (/^#{2,6} /.test(line)) {
      const text = line.replace(/^#+ /, "").trim();
      blocks.push({ type: "heading", level: line.startsWith("## ") ? 2 : 3, text, id: headingId(text) });
      open = false;
    } else if (LIST_ITEM.test(line)) {
      const ordered = /^\d/.test(line);
      const item = line.replace(LIST_ITEM, "").trim();
      // A blank line between items keeps them in one list, as Markdown does.
      if (block?.type === "list" && block.ordered === ordered) block.items.push(item);
      else blocks.push({ type: "list", ordered, items: [item] });
      open = true;
    } else if (line.startsWith(">")) {
      const text = line.replace(/^>\s?/, "");
      if (open && block?.type === "quote") block.text += ` ${text}`;
      else blocks.push({ type: "quote", text });
      open = true;
    } else if (line.trimStart().startsWith("|")) {
      if (/^\|?[\s|:-]+\|?$/.test(line.trim())) continue; // the |---| line under the header
      if (open && block?.type === "table") block.rows.push(cells(line));
      else blocks.push({ type: "table", header: cells(line), rows: [] });
      open = true;
    } else if (open && block?.type === "list") {
      block.items[block.items.length - 1] += ` ${line.trim()}`;
    } else if (open && block?.type === "text") {
      block.text += ` ${line.trim()}`;
    } else {
      blocks.push({ type: "text", text: line.trim() });
      open = true;
    }
  }
  return { title, blocks };
}
