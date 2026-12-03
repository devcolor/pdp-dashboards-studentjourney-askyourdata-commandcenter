import { Fragment } from "react";

/** `**bold**` or `*italic*`, the two marks text here can carry. */
const MARKS = /(\*\*[^*]+\*\*|\*[^*]+\*)/;

/**
 * Text with **bold** and *italic* shown as such, and the markers hidden. Nothing else is read as formatting, so a
 * bullet or definition stays text, never HTML.
 */
export function FormattedText({ text }: { text: string }) {
  return text
    .split(MARKS)
    .map((part, index) =>
      part.startsWith("**") && part.endsWith("**") && part.length > 4 ? (
        <strong key={index}>{part.slice(2, -2)}</strong>
      ) : part.startsWith("*") && part.endsWith("*") && part.length > 2 ? (
        <em key={index}>{part.slice(1, -1)}</em>
      ) : (
        <Fragment key={index}>{part}</Fragment>
      ),
    );
}

/** The text without its markers, for places that can't show formatting, like a one-line summary. */
export function stripFormatting(text: string): string {
  return text.replace(/\*+/g, "");
}
