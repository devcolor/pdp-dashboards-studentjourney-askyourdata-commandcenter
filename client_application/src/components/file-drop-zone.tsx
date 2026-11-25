"use client";

import { FileUp, X } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { formatBytes } from "@/lib/uploads";
import { cn } from "@/lib/utils";

/**
 * A box to drop a file on, or click to pick one. The chosen file shows inside it, with a way to remove it.
 * CSV by default; pass `accept` and `fileKind` for another type.
 */
export function FileDropZone({
  file,
  problem,
  maxBytes,
  onChoose,
  accept = ".csv,text/csv",
  fileKind = "CSV",
}: {
  file: File | null;
  /** Why the chosen file can't be used, e.g. too large. */
  problem: string | null;
  maxBytes: number;
  onChoose: (file: File | null) => void;
  accept?: string;
  fileKind?: string;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setDragging] = useState(false);

  return (
    <div className="flex flex-col gap-2">
      <label
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          onChoose(event.dataTransfer.files[0] ?? null);
        }}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed p-8 text-center transition-colors",
          "focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-ring hover:bg-muted/50",
          isDragging && "border-foreground bg-muted",
        )}
      >
        <FileUp aria-hidden className="size-6 text-muted-foreground" />
        {file ? (
          <span className="text-sm font-medium">
            {file.name} <span className="font-normal text-muted-foreground">· {formatBytes(file.size)}</span>
          </span>
        ) : (
          <>
            <span className="text-sm font-medium">Drop a {fileKind} here, or click to choose one</span>
            <span className="text-xs text-muted-foreground">UTF-8, up to {formatBytes(maxBytes)}</span>
          </>
        )}
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          className="sr-only"
          onChange={(event) => onChoose(event.target.files?.[0] ?? null)}
        />
      </label>
      {file && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="self-start"
          onClick={() => {
            onChoose(null);
            if (inputRef.current) inputRef.current.value = "";
          }}
        >
          <X /> Remove file
        </Button>
      )}
      {problem && <p className="text-sm text-destructive">{problem}</p>}
    </div>
  );
}
