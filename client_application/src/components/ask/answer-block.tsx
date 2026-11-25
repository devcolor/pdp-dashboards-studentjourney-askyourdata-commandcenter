import { ChartDetails, ChartFigure } from "@/components/chart-studio/chart-preview";
import { Pill } from "@/components/pill";
import { QuestionBubble } from "@/components/question-bubble";
import type { Answer } from "@/lib/ask";
import { cn } from "@/lib/utils";

/** Where an answer came from, on its pill. */
function sourceLabel(answer: Answer): string {
  return answer.source === "insight" ? "Saved insight · no AI" : "AI answer";
}

/** What an answer without a chart says: why it couldn't answer, or its sentences. */
function withoutChart(answer: Answer): string {
  if (!answer.needsAttention) return answer.bullets.join(" ");
  return `Askme can’t answer this as it’s written: ${answer.needsAttention}`;
}

/**
 * What the Student Insight Builder hasn't written yet, said where it goes on the answer; Askme's answers have it all. Each is
 * shown only while its part is empty.
 */
export type Unwritten = { question?: string; title?: string; bullets?: string };

function UnwrittenNote({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <p className={cn("rounded-xl border border-dashed px-4 py-2.5 text-sm text-muted-foreground", className)}>
      {children}
    </p>
  );
}

/**
 * One answer as in Example College A's first brief: the question, a chart, the takeaway, the fields used and the query
 * behind it.
 */
export function AnswerBlock({ answer, unwritten }: { answer: Answer; unwritten?: Unwritten }) {
  const { chart } = answer;
  const title = chart?.title ?? "This insight needs an analyst's attention";
  return (
    <article className="flex flex-col gap-6 rounded-2xl border bg-card p-5 @xl:p-6">
      <header className="flex flex-col gap-4">
        {/* Empty only in the Student Insight Builder, before the question is written. */}
        {answer.question ? (
          <QuestionBubble>{answer.question}</QuestionBubble>
        ) : (
          unwritten?.question && (
            <UnwrittenNote className="ml-auto w-fit max-w-[85%]">{unwritten.question}</UnwrittenNote>
          )
        )}
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-semibold tracking-tight">{title}</h2>
          <span className="flex flex-wrap justify-end gap-1.5">
            {/* Not while it's being built in the Student Insight Builder: it isn't a saved insight yet. */}
            {!unwritten && <Pill>{sourceLabel(answer)}</Pill>}
            <Pill variant="solid">Synthetic data</Pill>
          </span>
        </div>
        {unwritten?.title && <p className="-mt-2 text-xs text-muted-foreground">{unwritten.title}</p>}
        {answer.dataUpdatedAt && (
          <p className="-mt-2 text-xs text-muted-foreground">
            Based on the latest data, last updated{" "}
            {new Date(answer.dataUpdatedAt).toLocaleDateString(undefined, { dateStyle: "medium" })}.
          </p>
        )}
      </header>

      {chart ? (
        <>
          <ChartFigure result={chart} kind={chart.kind} />

          {/* Empty only in the Student Insight Builder, before a bullet is written. */}
          {answer.bullets.length === 0 && unwritten?.bullets && <UnwrittenNote>{unwritten.bullets}</UnwrittenNote>}
          {answer.bullets.length > 0 && (
            <div className="rounded-r-xl border-l-2 border-brand bg-muted/60 px-4 py-3">
              <p className="text-[11px] font-semibold tracking-widest text-muted-foreground uppercase">Answer</p>
              <ul className="mt-1.5 flex list-disc flex-col gap-1 pl-4 font-medium">
                {answer.bullets.map((bullet) => (
                  <li key={bullet}>{bullet}</li>
                ))}
              </ul>
            </div>
          )}

          <footer className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
              Fields used:
              {chart.fields.map((field) => (
                <span key={field} className="rounded-lg bg-muted px-2 py-0.5 text-foreground">
                  {field}
                </span>
              ))}
            </div>
            <ChartDetails result={chart} kind={chart.kind} />
          </footer>
        </>
      ) : (
        <p role="status" className="rounded-xl border border-dashed p-6 text-sm text-muted-foreground">
          {withoutChart(answer)}
        </p>
      )}
    </article>
  );
}
