"use client";

import { Dialog } from "@base-ui/react/dialog";
import { Upload } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { UPLOADER_NAME_MAX } from "@/lib/uploader-name";

/**
 * Asks who's uploading, before the first upload from this browser or when they choose to change it. The name is
 * stored with the upload as "uploaded by", in the upload log and on every row.
 */
export function UploaderNameDialog({
  open,
  initialName,
  uploadsOnSave,
  onOpenChange,
  onSave,
}: {
  open: boolean;
  initialName: string;
  /** Saving also uploads: asked before an upload, not from "Change". */
  uploadsOnSave: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (name: string) => void;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Backdrop className="fixed inset-0 z-50 bg-black/10 transition-opacity duration-150 data-ending-style:opacity-0 data-starting-style:opacity-0 supports-backdrop-filter:backdrop-blur-xs" />
        <Dialog.Popup className="fixed top-1/2 left-1/2 z-50 flex w-[calc(100%-2rem)] max-w-sm -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-2xl border bg-popover p-5 text-sm text-popover-foreground shadow-lg transition duration-150 data-ending-style:opacity-0 data-starting-style:opacity-0">
          {/* Remade each time it opens, so it starts from the saved name. */}
          {open && (
            <NameForm
              initialName={initialName}
              uploadsOnSave={uploadsOnSave}
              onSave={onSave}
              onCancel={() => onOpenChange(false)}
            />
          )}
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function NameForm({
  initialName,
  uploadsOnSave,
  onSave,
  onCancel,
}: {
  initialName: string;
  uploadsOnSave: boolean;
  onSave: (name: string) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState(initialName);
  const trimmed = name.trim();

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (trimmed) onSave(trimmed);
      }}
    >
      <div className="flex flex-col gap-1">
        <Dialog.Title className="font-heading text-base font-medium">Who&rsquo;s uploading?</Dialog.Title>
        <Dialog.Description className="text-muted-foreground">
          Your name is saved with each upload as who uploaded it, in the history and on every row. This browser
          remembers it.
        </Dialog.Description>
      </div>
      <label className="flex flex-col gap-1.5">
        <span className="text-xs font-medium">Your name</span>
        <Input
          autoFocus
          autoComplete="name"
          maxLength={UPLOADER_NAME_MAX}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={!trimmed}>
          {uploadsOnSave && <Upload />}
          {uploadsOnSave ? "Save and upload" : "Save"}
        </Button>
      </div>
    </form>
  );
}
