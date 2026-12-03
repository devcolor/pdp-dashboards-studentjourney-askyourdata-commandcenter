import { Eyebrow } from "@/components/eyebrow";
import { Badge } from "@/components/ui/badge";
import { datasetLabel, describeColumnRule, type UploadDataset } from "@/lib/uploads";

/** The columns the chosen dataset is checked against, from its source.yaml. */
export function DatasetColumns({ dataset }: { dataset: UploadDataset }) {
  return (
    <section aria-labelledby="dataset-columns-heading" className="flex flex-col gap-3 rounded-2xl border p-5">
      <div className="flex flex-col gap-1">
        <Eyebrow>Checked against</Eyebrow>
        <h3 id="dataset-columns-heading" className="font-medium">
          {datasetLabel(dataset.key, dataset.college)}
        </h3>
        <p className="text-sm text-muted-foreground">
          The rules come from{" "}
          <code className="font-mono text-xs">normalized-data-model/sources/{dataset.key}/source.yaml</code>.
          {dataset.unique_key.length > 0 && ` No two rows may share ${dataset.unique_key.join(", ")}.`}
        </p>
      </div>
      <ul className="flex flex-col divide-y text-sm">
        {dataset.columns.map((column) => (
          <li key={column.name} className="flex flex-col gap-0.5 py-2">
            <span className="flex items-center gap-2">
              <code className="font-mono text-xs font-medium">{column.name}</code>
              {column.required && <Badge variant="outline">Required</Badge>}
            </span>
            <span className="text-xs text-muted-foreground">{describeColumnRule(column)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
