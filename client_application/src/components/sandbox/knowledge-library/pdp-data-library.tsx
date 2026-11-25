"use client";

import { ChevronRight, SearchX } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { FormattedText, stripFormatting } from "@/components/formatted-text";
import { Pill } from "@/components/pill";
import { SearchInput } from "@/components/search-input";
import { SegmentedControl } from "@/components/segmented-control";
import { searchWords } from "@/lib/search";
import type { DefinitionBlock, PdpField, PdpFile, PdpFileInfo } from "@/lib/pdp-dictionary";

type FileTab = PdpFile | "all";

/** A search can open the fields it finds, when there are only a few. */
const OPEN_WHEN_AT_MOST = 3;

/**
 * The Knowledge Library's PDP Data group: every field in PDP's three files, searchable by name, our column name or
 * anything in its definition, filtered by file. It starts on the fields our data has; unchecking shows all of PDP's.
 */
export function PdpDataLibrary({ fields, files }: { fields: PdpField[]; files: PdpFileInfo[] }) {
  const [search, setSearch] = useState("");
  const [file, setFile] = useState<FileTab>("all");
  const [onlyOurs, setOnlyOurs] = useState(true);

  const words = searchWords(search);
  // The checkbox applies first, so the tab counts say what each tab will show.
  const shown = onlyOurs ? fields.filter((field) => field.columns.length > 0) : fields;
  const inScope = shown.filter((field) => file === "all" || field.file === file);
  const matches = inScope
    .map((field) => ({ field, score: score(field, words) }))
    .filter((match) => match.score > 0)
    .sort((a, b) => b.score - a.score)
    .map((match) => match.field);
  const opened = words.length > 0 && matches.length <= OPEN_WHEN_AT_MOST;

  const tabs = [
    { id: "all" as const, label: `All (${shown.length})` },
    ...files.map((each) => ({
      id: each.id,
      label: `${each.label} (${shown.filter((field) => field.file === each.id).length})`,
    })),
  ];
  // While searching, the best matches come first; otherwise each file's fields stay in PDP's order, under its name.
  const groups =
    words.length > 0
      ? [{ file: null, fields: matches }]
      : files
          .filter((each) => file === "all" || each.id === file)
          // The fields that identify a student go last: they're never in our data, so they're rarely what's wanted.
          .map((each) => ({
            file: each,
            fields: matches
              .filter((field) => field.file === each.id)
              .sort((a, b) => Number(a.identifiesStudent) - Number(b.identifiesStudent)),
          }))
          .filter((group) => group.fields.length > 0);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-4">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search a field, a column or a word in a definition, like “gateway” or “Pell”"
          label="Search PDP's definitions"
          className="max-w-2xl"
        />
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <SegmentedControl label="Which file" options={tabs} value={file} onChange={setFile} />
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={onlyOurs}
              onChange={(event) => setOnlyOurs(event.target.checked)}
              className="size-4"
            />
            Only fields in our data
          </label>
        </div>
        {words.length > 0 && (
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {matches.length} {matches.length === 1 ? "field matches" : "fields match"}
          </p>
        )}
      </div>

      {matches.length === 0 && words.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="None of these fields are in our data yet"
          description="Uncheck “Only fields in our data” to read PDP's definitions for them."
        />
      ) : matches.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No definitions match"
          description="Try another word, or choose All files. PDP's definitions use words like “cohort”, “credential” and “gateway”."
        />
      ) : (
        groups.map((group) => (
          <section
            key={group.file?.id ?? "results"}
            aria-label={group.file?.label ?? "Search results"}
            className="flex flex-col gap-3"
          >
            {group.file && (
              <div>
                <h3 className="font-semibold tracking-tight">{group.file.label} file</h3>
                <p className="text-sm text-muted-foreground">
                  {group.file.about} <span className="font-mono text-xs">{group.file.source}</span>
                </p>
              </div>
            )}
            <ul className="flex flex-col divide-y overflow-hidden rounded-2xl border">
              {group.fields.map((field) => (
                <li key={field.id}>
                  <FieldEntry
                    field={field}
                    fileLabel={group.file ? null : (files.find((each) => each.id === field.file)?.label ?? null)}
                    open={opened}
                  />
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}

/** A name match counts most, then a column, then the definition. Zero means it doesn't match every word. */
function score(field: PdpField, words: string[]): number {
  if (words.length === 0) return 1;
  const name = field.name.toLowerCase();
  const columns = field.columns.join(" ").toLowerCase();
  const definition = blocksText(field.blocks).toLowerCase();
  let total = 0;
  for (const word of words) {
    const points =
      (name.includes(word) ? 10 : 0) + (columns.includes(word) ? 5 : 0) + (definition.includes(word) ? 1 : 0);
    if (points === 0) return 0;
    total += points;
  }
  return total;
}

function blocksText(blocks: DefinitionBlock[]): string {
  return blocks.map((block) => (block.type === "text" ? block.text : block.items.join(" "))).join(" ");
}

function FieldEntry({ field, fileLabel, open }: { field: PdpField; fileLabel: string | null; open: boolean }) {
  const [first] = field.blocks;
  const summary = first?.type === "text" ? stripFormatting(first.text) : "";

  return (
    // The key resets it when a search opens or closes it.
    <details key={String(open)} open={open} className="group">
      <summary className="flex cursor-pointer list-none gap-3 px-4 py-3 hover:bg-muted/50 [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden
          className="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90"
        />
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium">{field.name}</span>
            {fileLabel && <Pill>{fileLabel}</Pill>}
            {field.columns.map((column) => (
              <Pill key={column} className="font-mono">
                {column}
              </Pill>
            ))}
            {field.identifiesStudent && (
              <Pill variant="solid">{field.columns.length > 0 ? "Hashed before upload" : "Never uploaded"}</Pill>
            )}
          </span>
          <span className="line-clamp-1 text-sm text-muted-foreground group-open:hidden">{summary}</span>
        </span>
      </summary>
      <div className="flex flex-col gap-3 pr-4 pb-4 pl-11 text-sm">
        {field.blocks.map((block, index) =>
          block.type === "text" ? (
            <p key={index} className="max-w-3xl">
              <FormattedText text={block.text} />
            </p>
          ) : (
            <ul key={index} className="flex max-w-3xl list-disc flex-col gap-1 pl-5">
              {block.items.map((item) => (
                <li key={item}>
                  <FormattedText text={item} />
                </li>
              ))}
            </ul>
          ),
        )}
        <p className="text-xs text-muted-foreground">
          {field.identifiesStudent
            ? field.columns.length > 0
              ? `This identifies a student, so it never reaches us. Before uploading, each college turns it into ${field.columns.join(" and ")}, our name for an anonymized ID made with a key only the college holds.`
              : "This identifies a student, so colleges remove it before uploading. It's never in our data."
            : field.columns.length > 0
              ? `In our data as ${field.columns.join(" and ")}.`
              : "Not in our data yet."}
          {field.fromOurNotes &&
            " PDP's dictionary doesn't define this one; the definition is from our notes on the synthetic data."}
        </p>
      </div>
    </details>
  );
}
