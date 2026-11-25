"use client";

import { TriangleAlert } from "lucide-react";

import { DataTable, type DataTableColumn } from "@/components/data-table";
import { LoadError } from "@/components/load-error";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { CollegeUploadState } from "@/hooks/use-college-upload";
import {
  datasetLabel,
  describeUploader,
  LOG_OPENED,
  nextLogLimit,
  type UploadLogEntry,
  type UploadOptions,
} from "@/lib/uploads";

function historyColumns(collegeNames: Map<string, string>): DataTableColumn<UploadLogEntry>[] {
  return [
    {
      id: "when",
      label: "When",
      renderCell: (entry) =>
        new Date(entry.uploaded_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }),
    },
    { id: "college", label: "College", renderCell: (entry) => collegeNames.get(entry.college) ?? entry.college },
    {
      id: "by",
      label: "By",
      renderCell: (entry) => (
        <span className={entry.uploaded_by === null ? "text-muted-foreground" : undefined}>
          {describeUploader(entry.uploaded_by)}
        </span>
      ),
    },
    { id: "dataset", label: "Dataset", renderCell: (entry) => datasetLabel(entry.dataset, entry.college) },
    {
      id: "file",
      label: "File",
      mayWrap: true,
      renderCell: (entry) => <code className="font-mono text-xs">{entry.file_name}</code>,
    },
    { id: "rows", label: "Rows", isNumber: true, renderCell: (entry) => entry.row_count.toLocaleString() },
    {
      id: "result",
      label: "Result",
      renderCell: (entry) =>
        entry.loaded ? (
          <Badge variant="secondary">Loaded</Badge>
        ) : (
          <Badge variant="destructive">
            Rejected · {entry.error_count} {entry.error_count === 1 ? "error" : "errors"}
          </Badge>
        ),
    },
  ];
}

/** The latest uploads, newest first, passed or not. Refreshed after every upload. */
export function UploadHistory({
  upload,
  colleges,
}: {
  upload: CollegeUploadState;
  colleges: UploadOptions["colleges"];
}) {
  const { log } = upload;
  const columns = historyColumns(new Map(colleges.map((college) => [college.code, college.name])));

  return (
    <section aria-labelledby="upload-history-heading" className="flex flex-col gap-3">
      <div className="flex items-baseline justify-between gap-3">
        <h3 id="upload-history-heading" className="font-medium">
          Upload history
        </h3>
        {log.status === "success" && log.data.total > 0 && (
          <span className="text-xs text-muted-foreground">
            The latest {log.data.items.length.toLocaleString()} of {log.data.total.toLocaleString()}, from the
            data_uploads log
          </span>
        )}
      </div>
      {log.status === "loading" && <Skeleton className="h-32 rounded-2xl" />}
      {log.status === "error" && (
        <LoadError
          title="The upload history couldn't load."
          message={log.message}
          onRetry={upload.refreshLog}
          className="rounded-2xl border p-6"
        />
      )}
      {log.status === "success" && !log.data.ready && (
        <Alert>
          <TriangleAlert />
          <AlertTitle>No upload history yet.</AlertTitle>
          <AlertDescription>{log.data.message}</AlertDescription>
        </Alert>
      )}
      {log.status === "success" && log.data.ready && log.data.items.length === 0 && (
        <p className="rounded-2xl border border-dashed p-6 text-center text-sm text-muted-foreground">
          No uploads yet.
        </p>
      )}
      {log.status === "success" && log.data.items.length > 0 && (
        <DataTable columns={columns} rows={log.data.items} density="compact" />
      )}
      {log.status === "success" && log.data.items.length < log.data.total && (
        <ShowMoreButton upload={upload} shown={log.data.items.length} total={log.data.total} />
      )}
    </section>
  );
}

/** "Show more" opens the history from 5 to 20; after that, "Load 20 more" adds up to 20 at a time. */
function ShowMoreButton({ upload, shown, total }: { upload: CollegeUploadState; shown: number; total: number }) {
  // Asked for more than is showing, and there is more: the next page is on its way.
  const isLoading = upload.logLimit > shown;
  const next = Math.min(nextLogLimit(shown), total) - shown;
  return (
    <div className="flex justify-center">
      <Button variant="outline" size="sm" onClick={upload.showMoreLog} disabled={isLoading}>
        {isLoading ? "Loading…" : shown < LOG_OPENED ? "Show more" : `Load ${next.toLocaleString()} more`}
      </Button>
    </div>
  );
}
