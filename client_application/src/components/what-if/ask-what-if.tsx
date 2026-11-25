"use client";

import { Sparkles } from "lucide-react";
import { useRef, useState } from "react";

import { AiOffPanel } from "@/components/ai-off-panel";
import { Notice } from "@/components/notice";
import { ASK_ABOUT_GROUPS, QuestionBox } from "@/components/question-box";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { useScopeCollege } from "@/hooks/use-college";
import { describeUnavailable, unavailableReason } from "@/lib/ai-unavailable";
import { describeError } from "@/lib/errors";
import { percent } from "@/lib/what-if";
import { fetchAskmeWithAiStatus } from "@/services/askme-with-ai";
import { understandWhatIf, type WhatIfOptions, type WhatIfUnderstood } from "@/services/what-if";

/** What the page still does while AI can't be used. */
const WITHOUT_AI = {
  feature: "Askme What-If",
  stillWorks: "You can still pick an outcome and what more students could do below.",
};

type Asked =
  { status: "idle" | "working" } | { status: "done"; result: WhatIfUnderstood } | { status: "error"; message: string };

/**
 * Askme What-If: a what-if in plain English, read into the page's choices below. The AI only picks them; the page
 * measures them on the database as if they'd been picked. While AI can't be used, it says so calmly instead.
 */
export function AskWhatIf({
  options,
  outcome,
  onUnderstood,
}: {
  options: WhatIfOptions;
  /** The outcome chosen below: kept when a question names none. */
  outcome: string;
  onUnderstood: (understood: WhatIfUnderstood & { lever: string }) => void;
}) {
  const college = useScopeCollege();
  const { resource: status, setData: setStatus } = useApiResource(fetchAskmeWithAiStatus);
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState<Asked>({ status: "idle" });
  // Only the latest question's reading is kept: an earlier one can arrive after it.
  const latest = useRef(0);

  if (status.status === "loading") return <Skeleton className="h-28 rounded-2xl" />;
  if (status.status === "error")
    return <Notice>Askme What-If couldn&apos;t be checked just now. The lists below still work.</Notice>;
  const current = status.data;
  const { reason, message } = current.what_if;
  if (reason) return <AiOffPanel {...describeUnavailable(reason, message ?? "", WITHOUT_AI)} />;

  const isBusy = asked.status === "working";
  const example = options.levers.find((lever) => !lever.note) ?? options.levers[0];

  async function ask(text: string) {
    const request = ++latest.current;
    setAsked({ status: "working" });
    try {
      const result = await understandWhatIf(text, college);
      if (request !== latest.current) return;
      setAsked({ status: "done", result });
      const { lever } = result;
      if (lever) onUnderstood({ ...result, lever });
    } catch (error) {
      if (request !== latest.current) return;
      const off = unavailableReason(error);
      // AI was turned off (or its models disallowed) since the page loaded: say so calmly, as on arrival.
      if (off) setStatus({ ...current, what_if: { ready: false, reason: off, message: describeError(error) } });
      setAsked(off ? { status: "idle" } : { status: "error", message: describeError(error) });
    }
  }

  return (
    <QuestionBox
      id="what-if-question"
      label={
        <>
          <Sparkles aria-hidden className="size-4 text-muted-foreground" />
          Ask a what-if
        </>
      }
      question={question}
      onQuestionChange={setQuestion}
      placeholder={example ? `What if 20 more students ${example.action}?` : undefined}
      note={`${ASK_ABOUT_GROUPS} Your question fills in the choices below.`}
      submitLabel={isBusy ? "Reading…" : "Ask"}
      busy={isBusy}
      rule={current}
      onAsk={(text) => void ask(text)}
      className="rounded-2xl border bg-card p-5 @xl:p-6"
    >
      <Reading asked={asked} options={options} chosenOutcome={outcome} />
    </QuestionBox>
  );
}

/** What the question was read as, and by which model; or why it couldn't be. */
function Reading({ asked, options, chosenOutcome }: { asked: Asked; options: WhatIfOptions; chosenOutcome: string }) {
  if (asked.status === "error")
    return (
      <p role="alert" className="text-sm text-destructive">
        {asked.message}
      </p>
    );
  if (asked.status !== "done") return null;
  const { result } = asked;
  if (result.not_answerable) return <Notice>{result.not_answerable} You can pick from the lists below instead.</Notice>;

  const outcome = options.outcomes.find((o) => o.id === (result.outcome ?? chosenOutcome));
  const lever = options.levers.find((l) => l.id === result.lever);
  return (
    <div role="status" className="flex flex-col gap-1 rounded-xl bg-muted px-4 py-3 text-sm">
      <p>
        Read as
        {result.outcome && (
          <>
            {" "}
            <span className="font-medium">{outcome?.label}</span>
          </>
        )}
        : {`what if ${result.students ? `${result.students} ` : ""}more students ${lever?.action}?`}
        {result.goal !== null && ` Goal: ${percent(result.goal)}.`}
        {result.work !== null && ` With ${result.work.toLocaleString()} ${lever?.plans}.`}
        {!result.outcome && ` Showing ${outcome?.label.toLowerCase()}; change it below.`}
      </p>
      <p className="text-xs text-muted-foreground">Read by {result.model_label}.</p>
    </div>
  );
}
