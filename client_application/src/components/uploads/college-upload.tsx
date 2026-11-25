"use client";

import { CircleX } from "lucide-react";

import { LoadError } from "@/components/load-error";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { DatasetColumns } from "@/components/uploads/dataset-columns";
import { PrivacyNote } from "@/components/uploads/privacy-note";
import { UploadForm } from "@/components/uploads/upload-form";
import { UploadHistory } from "@/components/uploads/upload-history";
import { UploadReportView } from "@/components/uploads/upload-report";
import { UploadStages } from "@/components/uploads/upload-stages";
import { useCollegeUpload } from "@/hooks/use-college-upload";

/**
 * Analyst Workspace › Data Uploads: for the chosen college, choose a dataset, drop a CSV, see what happened, and the log.
 * For Analysts and SuperAdmins: the page needs workspace.upload, and the API refuses anyone else.
 */
export function CollegeUpload() {
  const upload = useCollegeUpload();
  const { options, run } = upload;

  if (options.status === "loading") return <Skeleton className="h-96 rounded-2xl" />;
  if (options.status === "error") {
    return (
      <LoadError
        title="The upload options couldn't load."
        message={options.message}
        onRetry={upload.retryOptions}
        className="rounded-2xl border p-6"
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <UploadStages run={run} uploadCount={upload.uploadCount} />
      <div className="grid gap-6 @4xl:grid-cols-2">
        <UploadForm upload={upload} options={options.data} />
        {upload.datasetDetails && <DatasetColumns dataset={upload.datasetDetails} />}
      </div>
      <PrivacyNote />
      {run.status === "uploading" && <Skeleton className="h-40 rounded-2xl" />}
      {run.status === "error" && (
        <Alert variant="destructive">
          <CircleX />
          <AlertTitle>The upload didn&rsquo;t go through.</AlertTitle>
          <AlertDescription>{run.message}</AlertDescription>
        </Alert>
      )}
      {run.status === "done" && <UploadReportView report={run.report} />}
      <UploadHistory upload={upload} colleges={options.data.colleges} />
    </div>
  );
}
