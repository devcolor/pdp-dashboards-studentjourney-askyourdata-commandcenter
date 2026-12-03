"use client";

import { type ReactNode, useMemo } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import type { AskmeWithAiStatus } from "@/services/askme-with-ai";

/** Under every AI question box, before anyone types: the AI declines a question about one person, and it isn't kept. */
export const ASK_ABOUT_GROUPS = "Ask about groups of students.";

type IdentifierRule = Pick<AskmeWithAiStatus, "identifier_pattern" | "identifier_warning">;

/**
 * An Askme with AI question box. A question naming a student identifier, by the server's own rule, can't be sent,
 * not even to be refused. `label` (hidden when `hideLabel`) names the box; `note` says what happens to a question;
 * `children` show below, inside the form.
 */
export function QuestionBox({
  id,
  label,
  hideLabel = false,
  above,
  question,
  onQuestionChange,
  placeholder,
  note,
  submitLabel,
  busy,
  rule,
  onAsk,
  className,
  children,
}: {
  id: string;
  label: ReactNode;
  hideLabel?: boolean;
  above?: ReactNode;
  question: string;
  onQuestionChange: (question: string) => void;
  placeholder?: string;
  note: string;
  submitLabel: string;
  busy: boolean;
  rule: IdentifierRule;
  onAsk: (question: string) => void;
  className?: string;
  children?: ReactNode;
}) {
  const identifier = useMemo(() => new RegExp(rule.identifier_pattern, "i"), [rule.identifier_pattern]);
  const namesStudent = identifier.test(question);
  const canAsk = question.trim().length > 0 && !namesStudent && !busy;
  const noteId = `${id}-note`;

  return (
    <form
      className={cn("flex flex-col gap-3", className)}
      onSubmit={(event) => {
        event.preventDefault();
        if (canAsk) onAsk(question.trim());
      }}
    >
      {above}
      <label htmlFor={id} className={hideLabel ? "sr-only" : "flex items-center gap-2 font-semibold tracking-tight"}>
        {label}
      </label>
      <Textarea
        id={id}
        value={question}
        maxLength={500}
        rows={2}
        onChange={(event) => onQuestionChange(event.target.value)}
        placeholder={placeholder}
        aria-invalid={namesStudent}
        aria-describedby={noteId}
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p id={noteId} role={namesStudent ? "alert" : undefined} className="text-sm text-muted-foreground">
          {namesStudent ? rule.identifier_warning : note}
        </p>
        <Button type="submit" disabled={!canAsk} className="ml-auto">
          {submitLabel}
        </Button>
      </div>
      {children}
    </form>
  );
}
