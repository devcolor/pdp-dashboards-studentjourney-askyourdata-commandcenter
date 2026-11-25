"use client";

import { ArrowUp, Loader2 } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";

import { AnswerBlock } from "@/components/ask/answer-block";
import { SavedCollegeNote } from "@/components/ask/data-controls";
import { ChartOptionsProvider } from "@/components/chart-options-provider";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { useAsk } from "@/hooks/use-ask";
import { type Answer, type AskedQuestion, findAskedQuestion } from "@/lib/ask";
import { describeError } from "@/lib/errors";
import { routes } from "@/lib/routes";
import { askQuestion, fetchInsights, newQuestion } from "@/services/ask";
import type { CollegeId } from "@/services/charts";

/**
 * Askme's canvas: never blank. It shows the question opened (?answer=…), else the latest one asked, else the first
 * insight for the selected college. AI may match questions, but generated AI reports stay separate.
 */
export function AskCanvas() {
  return (
    <ChartOptionsProvider name="Askme">
      <Canvas />
    </ChartOptionsProvider>
  );
}

function Canvas() {
  const { askedQuestions, college } = useAsk();
  const answerId = useSearchParams().get("answer");
  const opened = findAskedQuestion(askedQuestions, answerId) ?? askedQuestions[0];
  const { resource, retry } = useCanvasAnswer(opened, college);

  return (
    <div className="flex flex-col gap-5">
      <CanvasQuestionBar />
      <SavedCollegeNote />
      <p className="text-sm text-muted-foreground">
        Askme can use AI to understand your question and find an existing insight. It does not generate a new analysis
        here. For that, use{" "}
        <Link href={routes.askmeWithAi} className="underline">
          Askme Analyst
        </Link>
        .
      </p>
      {resource.status === "loading" && (
        <Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label="Loading the answer" />
      )}
      {resource.status === "error" && (
        <LoadError title="This answer couldn't load." message={resource.message} onRetry={retry} className="min-h-72" />
      )}
      {resource.status === "success" &&
        (resource.data ? (
          <AnswerBlock key={resource.data.id} answer={resource.data} />
        ) : (
          <p className="rounded-2xl border border-dashed p-8 text-center text-sm text-muted-foreground">
            No saved insight answers this question. Browse{" "}
            <Link href={routes.askmeTopInsights} className="underline underline-offset-4">
              Top Student Insights
            </Link>
            .
          </p>
        ))}
    </div>
  );
}

/**
 * The answer the canvas shows, asked again on the latest data: the opened question's, or, on a first visit, the first
 * insight's for the college (shown, not kept as asked).
 */
function useCanvasAnswer(opened: AskedQuestion | undefined, college: CollegeId) {
  const { loadAnswer } = useAsk();
  const load = useCallback(async (): Promise<Answer | null> => {
    if (opened) return loadAnswer(opened);
    const [first] = await fetchInsights();
    return first ? askQuestion(newQuestion(first.question, college)) : null;
  }, [opened, college, loadAnswer]);
  return useApiResource(load);
}

function CanvasQuestionBar() {
  const { ask, isAwaitingAnswer } = useAsk();
  const exampleQuestion = "How many students finish gateway math?";
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function submit(typed: string) {
    const question = typed.trim();
    if (!question || busy) return;
    setBusy(true);
    setProblem(null);
    try {
      if (!(await ask(question))) return setProblem("unknown");
      setText("");
    } catch (error) {
      setProblem(describeError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void submit(text);
        }}
        className="flex items-center gap-2 rounded-2xl border bg-card p-1.5 pl-4 focus-within:ring-2 focus-within:ring-ring/40"
      >
        <label htmlFor="canvas-question" className="sr-only">
          Ask a question
        </label>
        <input
          id="canvas-question"
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Find a saved insight, like gateway math and English…"
          className="min-w-0 flex-1 bg-transparent py-2 text-sm outline-none placeholder:text-muted-foreground"
        />
        <button
          type="submit"
          disabled={!text.trim() || busy || isAwaitingAnswer}
          aria-label="Ask"
          className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-foreground text-background transition-opacity disabled:opacity-40"
        >
          {busy ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <ArrowUp aria-hidden className="size-4" />}
        </button>
      </form>
      <p role={problem ? "alert" : undefined} className="px-1 text-xs text-muted-foreground">
        {problem === "unknown" ? (
          <>
            Askme doesn&rsquo;t have a saved query for that yet. Try{" "}
            <Link href={routes.askmeTopInsights} className="underline underline-offset-4">
              Top Student Insights
            </Link>
            .
          </>
        ) : (
          (problem ?? (
            // One example to try, and the way to the rest: Top Student Insights holds them all, so no rows of chips here.
            <>
              Try{" "}
              <button
                type="button"
                onClick={() => submit(exampleQuestion)}
                className="text-foreground underline underline-offset-4"
              >
                &ldquo;{exampleQuestion}&rdquo;
              </button>{" "}
              or{" "}
              <Link href={routes.askmeTopInsights} className="font-medium text-foreground underline underline-offset-4">
                browse Top Student Insights
              </Link>
              .
            </>
          ))
        )}
      </p>
    </div>
  );
}
