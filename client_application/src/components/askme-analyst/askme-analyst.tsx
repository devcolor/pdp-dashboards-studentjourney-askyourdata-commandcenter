"use client";

import { Lightbulb, PencilLine } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useRef, useState } from "react";

import { AiOffPanel } from "@/components/ai-off-panel";
import { Answered } from "@/components/askme-analyst/answered";
import { SoundsLike } from "@/components/askme-analyst/sounds-like";
import { ChartOptionsProvider } from "@/components/chart-options-provider";
import { ChosenCollegeNote } from "@/components/chosen-college-note";
import { LoadError } from "@/components/load-error";
import { Panel } from "@/components/panel";
import { ProgressSteps } from "@/components/progress-steps";
import { ASK_ABOUT_GROUPS, QuestionBox } from "@/components/question-box";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getCollege } from "@/content/colleges";
import { useApiResource } from "@/hooks/use-api-resource";
import { useScopeCollege } from "@/hooks/use-college";
import { type AskmeStep, describeStep, PROGRESS_STEPS, type ProgressStep } from "@/lib/askme-analyst";
import { type AiUnavailable, describeUnavailable, unavailableReason } from "@/lib/ai-unavailable";
import { describeError } from "@/lib/errors";
import { answerQuestionHref, type InsightRef } from "@/lib/insight-builder";
import { askAnalyst, type AskmeAnalystResult, findSimilar } from "@/services/askme-analyst";
import { fetchAskmeWithAiStatus } from "@/services/askme-with-ai";
import type { CollegeId } from "@/services/charts";

/** The last question asked, for the college it was asked about. */
type Asked =
  | { status: "idle" }
  | ({ question: string; college: CollegeId; askedAnyway: boolean } & (
      | { status: "working"; step: ProgressStep; attempt: number; since: number; startedAt: number }
      | { status: "similar"; similar: InsightRef }
      /** AI can't be used, and no Student Insight answers it. */
      | { status: "unanswered" }
      | { status: "error"; message: string }
      | { status: "done"; result: AskmeAnalystResult; request: number; took: number }
    ));

/** What the page still does while AI can't be used. */
const ANALYST_WITHOUT_AI = {
  feature: "Askme Analyst",
  stillWorks: "You can still type a question to find Student Insights that already answer it.",
};

/** Why AI can't be used right now, and what to change; null while it can (or while that isn't known yet). */
type Unavailable = { reason: AiUnavailable; message: string } | null;

/**
 * Analyst Workspace › Askme Analyst: ask in plain English, and see the answer for the college chosen in
 * the college selector, the exact query that ran, and the insight draft that gives it. AI writes only the recipe; the
 * server runs it. An answer shows only while its college is the chosen one. While AI can't be used, the page says
 * so up front and still finds the Student Insights a question sounds like.
 */
export function AskmeAnalyst() {
  // Askme hands over a question no Student Insight answers (?question=): typed in, but asked only when they choose.
  // A new one starts the page over, even when it's already open beside Askme.
  const linked = useSearchParams().get("question") ?? "";
  return (
    <ChartOptionsProvider name="Askme Analyst">
      <Analyst key={linked} linked={linked} />
    </ChartOptionsProvider>
  );
}

function Analyst({ linked }: { linked: string }) {
  const college = useScopeCollege();
  const { resource: aiStatus, setData: setAiStatus, retry: retryStatus } = useApiResource(fetchAskmeWithAiStatus);
  const [question, setQuestion] = useState(linked);
  const [asked, setAsked] = useState<Asked>({ status: "idle" });
  // Only the latest question's answer is kept: an earlier one can arrive after it.
  const latest = useRef(0);
  const unavailable: Unavailable =
    aiStatus.status === "success" && aiStatus.data.analyst.reason
      ? { reason: aiStatus.data.analyst.reason, message: aiStatus.data.analyst.message ?? "" }
      : null;
  const shown: Asked = asked.status !== "idle" && asked.college !== college ? { status: "idle" } : asked;
  const isBusy = shown.status === "working";

  /**
   * First, a Student Insight it sounds like, if there is one. If not, AI is asked, or, while AI can't be used, the
   * page says nothing answers it yet. A failed check doesn't stop AI.
   */
  async function check(text: string, forCollege: CollegeId) {
    const request = ++latest.current;
    const about = { question: text, college: forCollege, askedAnyway: false };
    const startedAt = Date.now();
    setAsked({ ...about, status: "working", step: "insights", attempt: 1, since: startedAt, startedAt });
    const found = await findSimilar(text).then(
      (similar) => ({ similar, error: null }),
      (error: unknown) => ({ similar: null, error }),
    );
    if (request !== latest.current) return;
    if (found.similar) setAsked({ ...about, status: "similar", similar: found.similar });
    else if (!unavailable) void ask(text, forCollege, false, startedAt);
    else if (found.error) setAsked({ ...about, status: "error", message: describeError(found.error) });
    else setAsked({ ...about, status: "unanswered" });
  }

  /** AI writes the recipe and the server runs it, each step shown as the server starts it. */
  async function ask(text: string, forCollege: CollegeId, askedAnyway: boolean, startedAt = Date.now()) {
    const request = ++latest.current;
    const about = { question: text, college: forCollege, askedAnyway };
    setAsked({ ...about, status: "working", step: "writing", attempt: 1, since: Date.now(), startedAt });
    const onStep = (step: AskmeStep, attempt: number) => {
      if (request !== latest.current) return;
      setAsked((now) => (now.status === "working" ? { ...now, step, attempt, since: Date.now() } : now));
    };
    let next: Asked;
    try {
      const result = await askAnalyst(text, forCollege, onStep);
      next = { ...about, status: "done", result, request, took: Date.now() - startedAt };
    } catch (error) {
      const off = unavailableReason(error);
      if (!off) next = { ...about, status: "error", message: describeError(error) };
      else {
        // AI was turned off (or its models disallowed) since the page loaded: say so calmly, as on arrival.
        if (aiStatus.status === "success")
          setAiStatus({ ...aiStatus.data, analyst: { ready: false, reason: off, message: describeError(error) } });
        next = { status: "idle" };
      }
    }
    if (request === latest.current) setAsked(next);
  }

  return (
    <div className="flex flex-col gap-6">
      {aiStatus.status === "loading" && <Skeleton className="h-32 rounded-xl" />}
      {aiStatus.status === "error" && (
        <LoadError
          title="Askme Analyst couldn't be checked"
          message={aiStatus.message}
          onRetry={retryStatus}
          className="rounded-2xl border p-8"
        />
      )}
      {aiStatus.status === "success" && (
        <QuestionBox
          id="askme-analyst-question"
          label="Your question"
          hideLabel
          above={<ChosenCollegeNote lead="Asking about" collegeName={getCollege(college).name} />}
          question={question}
          onQuestionChange={setQuestion}
          placeholder="How does retention differ by gender across cohort years?"
          note={
            unavailable
              ? "Search existing Student Insights."
              : `${ASK_ABOUT_GROUPS} Returns a chart, its query, and a Student Insight draft.`
          }
          submitLabel={unavailable ? (isBusy ? "Finding…" : "Find a Student Insight") : isBusy ? "Working…" : "Ask"}
          busy={isBusy}
          rule={aiStatus.data}
          onAsk={(text) => void check(text, college)}
        />
      )}

      <Outcome asked={shown} unavailable={unavailable} onAsk={ask} />
    </div>
  );
}

/** `onAsk` asks AI: anyway when it sounds like a Student Insight there is, or again after an error. */
function Outcome({
  asked,
  unavailable,
  onAsk,
}: {
  asked: Asked;
  unavailable: Unavailable;
  onAsk: (question: string, college: CollegeId, askedAnyway: boolean) => void;
}) {
  switch (asked.status) {
    case "idle":
      if (unavailable)
        return <AiOffPanel {...describeUnavailable(unavailable.reason, unavailable.message, ANALYST_WITHOUT_AI)} />;
      return (
        <p className="flex items-center justify-center gap-2 rounded-2xl border border-dashed p-8 text-center text-sm font-semibold text-balance">
          <Lightbulb aria-hidden className="size-4 shrink-0 text-muted-foreground" />
          Turn new questions into charts and Student Insight drafts.
        </p>
      );
    case "working": {
      // While AI can't be used, there's one step: checking the Student Insights.
      const steps: readonly ProgressStep[] = unavailable ? ["insights"] : PROGRESS_STEPS;
      return (
        <ProgressSteps
          steps={steps.map((step) => describeStep(step, asked.attempt, asked.askedAnyway))}
          current={steps.indexOf(asked.step)}
          since={asked.since}
        />
      );
    }
    case "similar":
      return (
        <SoundsLike
          similar={asked.similar}
          unavailable={unavailable?.reason}
          onAskAnyway={() => onAsk(asked.question, asked.college, true)}
        />
      );
    case "unanswered":
      return <Unanswered question={asked.question} />;
    case "error":
      return (
        <LoadError
          title="Askme Analyst couldn't answer."
          message={asked.message}
          onRetry={() => onAsk(asked.question, asked.college, asked.askedAnyway)}
          className="min-h-48 rounded-2xl border"
        />
      );
    case "done":
      // A new answer starts over: its own chart type, and not saved.
      return <Answered key={asked.request} result={asked.result} took={asked.took} />;
  }
}

/** While AI can't be used: no Student Insight answers the question yet, so where to build one. */
function Unanswered({ question }: { question: string }) {
  return (
    <Panel aria-labelledby="unanswered-heading" className="gap-3">
      <h2 id="unanswered-heading" className="font-semibold tracking-tight">
        No Student Insight answers this yet
      </h2>
      <p className="text-sm text-balance">
        You can build one in the Student Insight Builder, or Askme Analyst can draft one once AI is on.
      </p>
      <Link href={answerQuestionHref(question)} className={buttonVariants({ size: "sm", className: "w-fit" })}>
        <PencilLine aria-hidden />
        Build it in Insight Builder
      </Link>
    </Panel>
  );
}
