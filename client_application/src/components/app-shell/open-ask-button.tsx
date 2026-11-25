"use client";

import { MessageCircleQuestion } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAsk } from "@/hooks/use-ask";
import { cn } from "@/lib/utils";

type OpenAskButtonProps = {
  /** "floating" sits over the page's bottom right corner; "inline" goes wherever it's placed. */
  placement?: "inline" | "floating";
  label?: string;
  className?: string;
};

/** Opens the Askme panel. Used in page headers, empty states and as the floating button. */
export function OpenAskButton({ placement = "inline", label = "Askme", className }: OpenAskButtonProps) {
  const { setAskPanelOpen } = useAsk();
  return (
    <Button
      size={placement === "floating" ? "lg" : "default"}
      className={cn(placement === "floating" && "absolute right-5 bottom-5 shadow-lg", className)}
      onClick={() => setAskPanelOpen(true)}
      title="Open Askme (⌘J)"
    >
      <MessageCircleQuestion />
      {label}
    </Button>
  );
}
