"use client";

import { ArrowRight, ArrowUp, RotateCw, Sparkles, X } from "lucide-react";
import Link from "next/link";

import { BraidBand } from "@/components/braid/braid-band";
import { Wordmark } from "@/components/braid/wordmark";
import { QuestionBubble } from "@/components/question-bubble";
import { Button, buttonVariants } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { getCollege } from "@/content/colleges";
import { getSectionById } from "@/content/sections";
import { useApiResource } from "@/hooks/use-api-resource";
import { useAsk } from "@/hooks/use-ask";
import { useIsMobile } from "@/hooks/use-mobile";
import { useAccess } from "@/hooks/use-me";
import { useQuestionDraft } from "@/hooks/use-question-draft";
import { useScrollToLatest } from "@/hooks/use-scroll-to-latest";
import { canOpenTab } from "@/lib/access";
import { askmeAnalystHref, type ChatMessage } from "@/lib/ask";
import { routes } from "@/lib/routes";
import { fetchInsights } from "@/services/ask";

/** How many of the Student Insights, in the colleges' priority order, the welcome offers to tap. */
const SUGGESTED = 3;

/**
 * Askme: docked beside the main area on desktop, a full-screen sheet on phones. A question finds the Student Insight
 * that answers it, with no new analysis; its answer opens in the main area. When none does, those who write insights
 * can take the question to Askme Analyst.
 */
export function AskPanel() {
  const { chatMessages, submitQuestion, startNewChat, isAwaitingAnswer, setAskPanelOpen } = useAsk();
  const conversationRef = useScrollToLatest<HTMLDivElement>(chatMessages.length + Number(isAwaitingAnswer));
  const isMobile = useIsMobile();
  // On phones the panel covers the page, so following a link closes it.
  const closeOnPhone = isMobile ? () => setAskPanelOpen(false) : undefined;

  return (
    <section aria-label="Askme" className="flex h-full min-h-0 flex-col">
      <header className="flex items-center justify-between gap-3 border-b px-5 py-4">
        <h2 className="font-semibold tracking-tight">Askme</h2>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="outline"
            size="icon"
            aria-label="Start over"
            title="Start over"
            onClick={startNewChat}
            disabled={isAwaitingAnswer}
          >
            <RotateCw />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close Askme"
            title="Close"
            onClick={() => setAskPanelOpen(false)}
          >
            <X />
          </Button>
        </div>
      </header>

      <div ref={conversationRef} className="min-h-0 flex-1 overflow-y-auto px-5 py-6">
        {chatMessages.length === 0 ? (
          <AskWelcome onChoose={submitQuestion} disabled={isAwaitingAnswer} />
        ) : (
          <ol className="flex flex-col gap-5">
            {chatMessages.map((message) => (
              <li key={message.id}>
                <ChatMessageItem
                  message={message}
                  onChoose={submitQuestion}
                  onFollowLink={closeOnPhone}
                  disabled={isAwaitingAnswer}
                />
              </li>
            ))}
            {isAwaitingAnswer && (
              <li className="flex items-center gap-2 text-sm text-muted-foreground" aria-live="polite">
                <span className="size-1.5 rounded-full bg-muted-foreground motion-safe:animate-pulse" />
                Looking through the Student Insights...
              </li>
            )}
          </ol>
        )}
      </div>

      <Link
        href={routes.askmeTopInsights}
        onClick={closeOnPhone}
        className="group mx-5 flex items-center justify-between gap-2 text-xs text-muted-foreground transition-colors hover:text-foreground"
      >
        Browse Top Student Insights
        <ArrowRight className="size-3.5 shrink-0 transition-transform group-hover:translate-x-0.5" aria-hidden />
      </Link>
      <QuestionComposer onSubmit={submitQuestion} disabled={isAwaitingAnswer} placeholder="Ask in your own words..." />
    </section>
  );
}

/**
 * Before the first question: the braid behind ASKME, what it's for at the chosen college, and the first few Student
 * Insights to tap. Without them (still loading, or they couldn't load), it's just the question.
 */
function AskWelcome({ onChoose, disabled }: { onChoose: (question: string) => Promise<void>; disabled: boolean }) {
  const { college } = useAsk();
  const { resource } = useApiResource(fetchInsights);
  const suggested = resource.status === "success" ? resource.data.slice(0, SUGGESTED) : [];

  return (
    <div className="flex h-full flex-col justify-center gap-6">
      <div className="relative isolate flex flex-col items-center gap-3 overflow-hidden py-10 text-center">
        <BraidBand />
        <Wordmark text="Askme" className="text-4xl" />
        <p className="text-sm text-balance text-muted-foreground">
          What do you want to know about {getCollege(college).name}?
        </p>
      </div>
      {suggested.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-xs font-medium text-muted-foreground">Asked often</p>
          <ul className="flex flex-col gap-2">
            {suggested.map((insight) => (
              <li key={insight.id}>
                <SuggestionButton question={insight.question} onChoose={onChoose} disabled={disabled} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function SuggestionButton({
  question,
  onChoose,
  disabled,
}: {
  question: string;
  onChoose: (question: string) => Promise<void>;
  disabled: boolean;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => void onChoose(question)}
      className="w-full rounded-xl border px-3 py-2 text-left text-sm hover:bg-muted disabled:opacity-50"
    >
      {question}
    </button>
  );
}

function ChatMessageItem({
  message,
  onChoose,
  onFollowLink,
  disabled,
}: {
  message: ChatMessage;
  onChoose: (question: string) => Promise<void>;
  onFollowLink?: () => void;
  disabled: boolean;
}) {
  if (message.role === "user") return <QuestionBubble>{message.text}</QuestionBubble>;
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm leading-relaxed">{message.text}</p>
      {message.suggestions?.length ? (
        <ul className="flex flex-col gap-2">
          {message.suggestions.map((item) => (
            <li key={item.id}>
              <SuggestionButton question={item.question} onChoose={onChoose} disabled={disabled} />
            </li>
          ))}
        </ul>
      ) : null}
      {message.answerHref && (
        <Link href={message.answerHref} onClick={onFollowLink} className="text-xs underline">
          Open the full result
        </Link>
      )}
      {message.unanswered && <AskAnalystLink question={message.unanswered} />}
    </div>
  );
}

/**
 * When no Student Insight answers a question: take it to Askme Analyst, already typed in, for those who write
 * insights (it answers with a new insight draft). Nobody else can open it, so nothing shows for them. Askme closes on
 * the way, on every screen: the answer, its query and its draft need the whole page.
 */
function AskAnalystLink({ question }: { question: string }) {
  const { setAskPanelOpen } = useAsk();
  const access = useAccess();
  const analyst = getSectionById("askme-with-ai");
  if (!access || !canOpenTab(analyst, analyst.tabs[0], access)) return null;
  return (
    <Link
      href={askmeAnalystHref(question)}
      onClick={() => setAskPanelOpen(false)}
      className={buttonVariants({ size: "sm", className: "self-start" })}
    >
      <Sparkles aria-hidden />
      Ask Askme Analyst
    </Link>
  );
}

function QuestionComposer({
  onSubmit,
  disabled,
  placeholder,
}: {
  onSubmit: (question: string) => void;
  disabled: boolean;
  placeholder: string;
}) {
  const { draftQuestion, setDraftQuestion, canSubmit, submitDraftQuestion, submitOnEnter } = useQuestionDraft(
    onSubmit,
    disabled,
  );

  return (
    <form
      className="p-4"
      onSubmit={(event) => {
        event.preventDefault();
        submitDraftQuestion();
      }}
    >
      <div className="flex flex-col gap-2 rounded-2xl bg-muted p-3 transition-shadow focus-within:ring-2 focus-within:ring-ring/30">
        <Textarea
          value={draftQuestion}
          onChange={(event) => setDraftQuestion(event.target.value)}
          onKeyDown={submitOnEnter}
          rows={2}
          placeholder={placeholder}
          maxLength={500}
          aria-label="Your question"
          className="max-h-40 min-h-12 resize-none border-0 bg-transparent p-1 shadow-none focus-visible:ring-0 dark:bg-transparent"
        />
        <div className="flex justify-end">
          <Button type="submit" size="icon" disabled={!canSubmit} aria-label="Send">
            <ArrowUp />
          </Button>
        </div>
      </div>
    </form>
  );
}
