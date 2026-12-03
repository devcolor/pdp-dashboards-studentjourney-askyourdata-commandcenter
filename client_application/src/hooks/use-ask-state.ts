"use client";

import { useRouter } from "next/navigation";
import { useCallback, useRef, useState, useSyncExternalStore } from "react";

import { useChatPanel } from "@/hooks/use-chat-panel";
import { useChatPanelDocks } from "@/hooks/use-chat-panel-docks";
import { useScopeCollege } from "@/hooks/use-college";
import {
  type Answer,
  type AskedQuestion,
  buildErrorMessage,
  buildQuestionMessage,
  buildReplyMessage,
  buildMatchMessage,
  type ChatMessage,
  getAnswerHref,
} from "@/lib/ask";
import { getAskedQuestions, NO_QUESTIONS, rememberQuestion, subscribeToAskedQuestions } from "@/lib/asked-questions";
import { describeError } from "@/lib/errors";
import { askQuestion, newQuestion, SavedInsightMatchNotice } from "@/services/ask";
import type { CollegeId } from "@/services/charts";

export type AskState = {
  isAskPanelOpen: boolean;
  setAskPanelOpen: (open: boolean) => void;
  toggleAskPanel: () => void;
  chatMessages: ChatMessage[];
  isAwaitingAnswer: boolean;
  /** The college new questions are about: the one chosen in the college selector. */
  college: CollegeId;
  /** Ask from the panel: the question and the reply join the conversation, and the answer opens on the canvas. */
  submitQuestion: (question: string) => Promise<void>;
  /** Ask and open the answer on the canvas; null when no insight answers it. Throws when the server can't be reached. */
  ask: (question: string, college?: CollegeId) => Promise<Answer | null>;
  /** An asked question's answer: from this visit if it's been answered, otherwise asked again, on the latest data. */
  loadAnswer: (asked: AskedQuestion) => Promise<Answer | null>;
  /** Clear the conversation. Asked questions stay. */
  startNewChat: () => void;
  /** Every question asked so far, newest first. They outlive the conversation and a reload. */
  askedQuestions: AskedQuestion[];
};

/** The Ask panel's conversation, the college and the asked questions, with the shell's chat panel as its open state. */
export function useAskState(): AskState {
  const router = useRouter();
  const chatPanelDocks = useChatPanelDocks();
  const {
    isChatPanelOpen: isAskPanelOpen,
    setChatPanelOpen: setAskPanelOpen,
    toggleChatPanel: toggleAskPanel,
  } = useChatPanel();
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [isAwaitingAnswer, setAwaitingAnswer] = useState(false);
  const college = useScopeCollege();
  const answers = useRef(new Map<string, Answer>());
  const pending = useRef(false);
  const askedQuestions = useSyncExternalStore(subscribeToAskedQuestions, getAskedQuestions, () => NO_QUESTIONS);

  const ask = useCallback(
    async (question: string, picked: CollegeId = college) => {
      if (pending.current) throw new Error("Wait for the current question to finish.");
      pending.current = true;
      setAwaitingAnswer(true);
      try {
        const answer = await askQuestion(newQuestion(question, picked));
        if (!answer) return null;
        answers.current.set(answer.id, answer);
        rememberQuestion(answer);
        router.push(getAnswerHref(answer.id));
        if (!chatPanelDocks) setAskPanelOpen(false);
        return answer;
      } finally {
        pending.current = false;
        setAwaitingAnswer(false);
      }
    },
    [college, router, chatPanelDocks, setAskPanelOpen],
  );

  const loadAnswer = useCallback(async (asked: AskedQuestion) => {
    const kept = answers.current.get(asked.id);
    if (kept) return kept;
    const answer = await askQuestion(asked);
    if (answer) answers.current.set(asked.id, answer);
    return answer;
  }, []);

  const submitQuestion = useCallback(
    async (question: string) => {
      const trimmed = question.trim();
      if (!trimmed) return;
      setChatMessages((previous) => [...previous, buildQuestionMessage(trimmed)]);
      try {
        const answer = await ask(trimmed);
        setChatMessages((previous) => [...previous, buildReplyMessage(answer)]);
      } catch (error) {
        setChatMessages((previous) => [
          ...previous,
          error instanceof SavedInsightMatchNotice
            ? buildMatchMessage(error.match, trimmed)
            : buildErrorMessage(describeError(error)),
        ]);
      }
    },
    [ask],
  );
  const startNewChat = useCallback(() => setChatMessages([]), []);

  return {
    isAskPanelOpen,
    setAskPanelOpen,
    toggleAskPanel,
    chatMessages,
    isAwaitingAnswer,
    college,
    submitQuestion,
    ask,
    loadAnswer,
    startNewChat,
    askedQuestions,
  };
}
