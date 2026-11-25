/** Read and write CSV (RFC 4180): quoted values may hold commas, quotes ("") and line breaks. */

type CsvRows = string[][];

/** Every row as its values. A leading byte-order mark is dropped; a final line break adds no row. */
export function parseCsv(text: string): CsvRows {
  const source = text.startsWith("﻿") ? text.slice(1) : text;
  const rows: CsvRows = [];
  let row: string[] = [];
  let value = "";
  let isQuoted = false;
  for (let index = 0; index < source.length; index++) {
    const character = source[index];
    if (isQuoted) {
      if (character === '"' && source[index + 1] === '"') {
        value += '"';
        index++;
      } else if (character === '"') {
        isQuoted = false;
      } else {
        value += character;
      }
    } else if (character === '"') {
      isQuoted = true;
    } else if (character === ",") {
      row.push(value);
      value = "";
    } else if (character === "\n" || character === "\r") {
      if (character === "\r" && source[index + 1] === "\n") index++;
      row.push(value);
      rows.push(row);
      row = [];
      value = "";
    } else {
      value += character;
    }
  }
  if (value !== "" || row.length > 0) {
    row.push(value);
    rows.push(row);
  }
  return rows;
}

/** Rows as CSV text, quoting only the values that need it. */
export function formatCsv(rows: CsvRows): string {
  const quote = (value: string) => (/[",\r\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value);
  return rows.map((row) => row.map(quote).join(",")).join("\r\n") + "\r\n";
}
