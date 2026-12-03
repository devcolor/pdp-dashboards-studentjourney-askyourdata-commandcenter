import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { journeyDatasets } from "@/content/student-journey";

/** Examples of college data Student Journey could join to PDP; which ones, each organization decides. */
export function CollegeDatasets() {
  return (
    <section aria-labelledby="college-data" className="flex flex-col gap-5">
      <div className="flex flex-col gap-1">
        <h2 id="college-data" className="text-xl font-semibold tracking-tight">
          College data used
        </h2>
        <p className="text-sm text-muted-foreground">
          To be discussed and determined by each organization. Example data sources include:
        </p>
      </div>
      <ul className="grid gap-3 @2xl:grid-cols-2">
        {journeyDatasets.map((dataset) => (
          <li key={dataset.title} className="flex flex-col gap-1 rounded-2xl border border-dashed p-5">
            <span className="font-medium">{dataset.title}</span>
            <span className="text-sm text-muted-foreground">{dataset.needs}</span>
            {dataset.example && (
              <Link
                href={dataset.example}
                className="mt-2 inline-flex w-fit items-center gap-1 text-sm font-medium underline-offset-4 hover:underline"
              >
                See the example
                <ArrowRight aria-hidden className="size-3.5" />
              </Link>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
