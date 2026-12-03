"use client";

import { ShieldCheck, Upload } from "lucide-react";
import { useState } from "react";

import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { FileDropZone } from "@/components/file-drop-zone";
import { LabeledSelect } from "@/components/labeled-select";
import { Button } from "@/components/ui/button";
import { UploaderNameDialog } from "@/components/uploads/uploader-name-dialog";
import type { CollegeUploadState } from "@/hooks/use-college-upload";
import { datasetLabel, type UploadOptions } from "@/lib/uploads";

/**
 * The upload form in three steps: the dataset, the file, send. It's for the college chosen in the college
 * selector, and says which. The file decides the rest: hashed Student_GUIDs are sent as is, and real IDs are
 * anonymized here first, with a key kept in this browser.
 */
export function UploadForm({ upload, options }: { upload: CollegeUploadState; options: UploadOptions }) {
  const datasetItems = upload.datasets.map((dataset) => ({
    value: dataset.key,
    label: datasetLabel(dataset.key, dataset.college),
  }));
  const columnItems = upload.header.map((name) => ({ value: name, label: name }));
  const hasRealIds = upload.needsAnonymizing;
  // Who's uploading is asked before the first upload; "Change" asks again without uploading.
  const [askingName, setAskingName] = useState<"upload" | "change" | null>(null);

  return (
    <>
      <form
        className="flex flex-col gap-6 rounded-2xl border bg-card p-5"
        onSubmit={(event) => {
          event.preventDefault();
          if (upload.uploaderName) void upload.upload();
          else setAskingName("upload");
        }}
      >
        <FormStep number={1} title="Choose the dataset">
          <div className="grid gap-3 @xl:@max-4xl:grid-cols-2 @5xl:grid-cols-2">
            <ChosenCollegeNote lead="Uploading for" collegeName={upload.collegeName} />
            {/* A new select per college: its options change with the college, and the old select's own state
              would otherwise pick a dataset the two lists share. */}
            <LabeledSelect
              key={upload.college}
              label="Dataset"
              items={datasetItems}
              value={upload.dataset}
              onValueChange={upload.setDataset}
            />
          </div>
        </FormStep>

        <FormStep number={2} title="Add the file">
          <FileDropZone
            file={upload.file}
            problem={upload.fileProblem}
            maxBytes={options.max_bytes}
            onChoose={upload.chooseFile}
          />
          {upload.file && upload.header.length > 0 && (
            <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
              <ShieldCheck aria-hidden className="mt-px size-3.5 shrink-0" />
              {hasRealIds
                ? "Real student IDs: they're anonymized here, in your browser, before the file is sent."
                : "Student IDs already anonymized: the file is sent as is."}
            </p>
          )}
          {hasRealIds && columnItems.length > 0 && (
            <LabeledSelect
              label="Column with the student IDs"
              items={columnItems}
              value={upload.idColumn}
              onValueChange={upload.setIdColumn}
            />
          )}
        </FormStep>

        <FormStep number={3} title="Upload it">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="max-w-md text-xs text-muted-foreground">
              A file that passes replaces this college&rsquo;s rows for the dataset. Only Analysts and SuperAdmins can
              upload.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              {upload.uploaderName && (
                <p className="text-xs text-muted-foreground">
                  Uploading as <span className="font-medium text-foreground">{upload.uploaderName}</span> ·{" "}
                  <button
                    type="button"
                    className="underline underline-offset-2"
                    onClick={() => setAskingName("change")}
                  >
                    Change
                  </button>
                </p>
              )}
              <Button type="submit" disabled={!upload.canUpload}>
                <Upload />
                {upload.run.status === "uploading" ? "Checking…" : hasRealIds ? "Anonymize and upload" : "Upload"}
              </Button>
            </div>
          </div>
        </FormStep>
      </form>
      <UploaderNameDialog
        open={askingName !== null}
        initialName={upload.uploaderName ?? ""}
        uploadsOnSave={askingName === "upload"}
        onOpenChange={(open) => !open && setAskingName(null)}
        onSave={(name) => {
          upload.setUploaderName(name);
          if (askingName === "upload") void upload.upload(name);
          setAskingName(null);
        }}
      />
    </>
  );
}

/** One numbered step of the upload form. */
function FormStep({ number, title, children }: { number: number; title: string; children: React.ReactNode }) {
  return (
    <fieldset className="flex min-w-0 flex-col gap-3">
      <legend className="mb-3 flex items-center gap-2 text-sm font-medium">
        <span
          aria-hidden
          className="flex size-6 shrink-0 items-center justify-center rounded-full bg-foreground text-xs font-semibold text-background tabular-nums"
        >
          {number}
        </span>
        <span>
          <span className="sr-only">Step {number}: </span>
          {title}
        </span>
      </legend>
      {children}
    </fieldset>
  );
}
