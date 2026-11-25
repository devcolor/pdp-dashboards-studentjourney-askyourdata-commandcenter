"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";

import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { LabeledSelect } from "@/components/labeled-select";
import { LoadError } from "@/components/load-error";
import { Notice } from "@/components/notice";
import { SegmentedControl } from "@/components/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import { AskWhatIf } from "@/components/what-if/ask-what-if";
import { WhatIfAnswerView } from "@/components/what-if/what-if-answer";
import { getCollege } from "@/content/colleges";
import { useApiResource } from "@/hooks/use-api-resource";
import { useScopeCollege } from "@/hooks/use-college";
import { choiceFromLink, COHORT_CHOICES } from "@/lib/what-if";
import {
  fetchWhatIfOptions,
  measureWhatIf,
  type WhatIfOptions,
  type WhatIfRequest,
  type WhatIfStart,
} from "@/services/what-if";

/** An answer that starts as usual: nothing named by a question. */
const NO_START: WhatIfStart = { students: null, goal: null, work: null };

/**
 * Askme What-If: pick an outcome and a lever, and see the gap in the chosen college's own data and what moving more
 * students across it could mean. The server measures; the page estimates as the slider moves. A question in plain
 * English can pick the choices instead: the AI only picks them.
 */
export function WhatIf() {
  const { resource, retry } = useApiResource(fetchWhatIfOptions);
  if (resource.status === "loading") return <Skeleton className="h-96 rounded-2xl" />;
  if (resource.status === "error")
    return (
      <LoadError
        title="Askme What-If couldn't load."
        message={resource.message}
        onRetry={retry}
        className="min-h-48 rounded-2xl border"
      />
    );
  return <Explorer options={resource.data} />;
}

function Explorer({ options }: { options: WhatIfOptions }) {
  const college = useScopeCollege();
  // Opened from a link (Askme Analyst hands a what-if over): start on its choices.
  const linked = choiceFromLink(useSearchParams(), options);
  const [outcome, setOutcome] = useState(linked.outcome ?? options.outcomes[0]?.id ?? "");
  // Otherwise start on a lever every college has, not one that needs a college's own upload.
  const [lever, setLever] = useState(
    linked.lever ?? (options.levers.find((l) => !l.note) ?? options.levers[0])?.id ?? "",
  );
  const [cohorts, setCohorts] = useState<(typeof COHORT_CHOICES)[number]["id"]>("1");
  // Where the answer starts: what a question named, until a choice is changed by hand.
  const [start, setStart] = useState<WhatIfStart>({ ...NO_START, students: linked.students ?? null });
  const chosenLever = options.levers.find((l) => l.id === lever);
  // Askme Planner shows for the levers whose work the data measures: name them while another is chosen.
  const planned = options.levers.filter((l) => l.plans);
  const plannerHint =
    chosenLever && !chosenLever.plans && planned.length > 0
      ? `choose ${planned.map((l) => l.label).join(" or ")} to see ${planned.length === 1 ? `the ${planned[0].plans}` : "what"} it would take.`
      : null;

  return (
    <div className="flex flex-col gap-6">
      <AskWhatIf
        options={options}
        outcome={outcome}
        onUnderstood={(understood) => {
          if (understood.outcome) setOutcome(understood.outcome);
          setLever(understood.lever);
          setStart({ students: understood.students, goal: understood.goal, work: understood.work });
        }}
      />
      <div className="flex flex-col gap-4 rounded-2xl border bg-card p-5 @xl:p-6">
        <ChosenCollegeNote lead="Exploring" collegeName={getCollege(college).name} />
        <div className="grid gap-3 @xl:grid-cols-2">
          <LabeledSelect
            label="Outcome"
            items={options.outcomes.map((o) => ({ value: o.id, label: o.label }))}
            value={outcome}
            onValueChange={(value) => {
              setOutcome(value);
              setStart(NO_START);
            }}
          />
          <LabeledSelect
            label="What if more students…"
            items={options.levers.map((l) => ({ value: l.id, label: l.label }))}
            value={lever}
            onValueChange={(value) => {
              setLever(value);
              setStart(NO_START);
            }}
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SegmentedControl label="Cohorts" options={COHORT_CHOICES} value={cohorts} onChange={setCohorts} />
          {chosenLever?.note && <p className="text-xs text-muted-foreground">{chosenLever.note}</p>}
        </div>
        {plannerHint && (
          <p className="text-xs text-muted-foreground">
            <span className="font-medium text-foreground">Askme Planner:</span> {plannerHint}
          </p>
        )}
      </div>
      <Measured request={{ college, outcome, lever, cohorts: Number(cohorts) }} start={start} />
    </div>
  );
}

/** The gap for these choices, measured again whenever one changes. */
function Measured({ request, start }: { request: WhatIfRequest; start: WhatIfStart }) {
  const key = JSON.stringify(request);
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds everything the request sends
  const load = useCallback(() => measureWhatIf(request), [key]);
  const { resource, retry } = useApiResource(load);

  if (resource.status === "loading") return <Skeleton className="h-80 rounded-2xl" />;
  if (resource.status === "error")
    // A 400 says why it can't be measured (too few students, no upload yet): advice, not a failure.
    return resource.httpStatus === 400 ? (
      <Notice>{resource.message}</Notice>
    ) : (
      <LoadError
        title="This what-if couldn't be measured."
        message={resource.message}
        onRetry={retry}
        className="min-h-48 rounded-2xl border"
      />
    );
  // A new answer, or new numbers asked about, starts it over; the previous one stays on screen until then.
  const { college, outcome, lever, first_cohort_year, cohort_year } = resource.data;
  return (
    <WhatIfAnswerView
      key={[college, outcome.id, lever.id, first_cohort_year, cohort_year, JSON.stringify(start)].join("/")}
      answer={resource.data}
      start={start}
    />
  );
}
