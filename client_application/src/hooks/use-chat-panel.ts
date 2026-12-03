"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

type ChatPanelState = {
  isChatPanelOpen: boolean;
  setChatPanelOpen: (open: boolean) => void;
  toggleChatPanel: () => void;
};

export const ChatPanelContext = createContext<ChatPanelState | null>(null);

/** The chat panel's state, for anything inside the app shell. */
export function useChatPanel(): ChatPanelState {
  const chatPanelState = useContext(ChatPanelContext);
  if (!chatPanelState) throw new Error("useChatPanel must be used inside ChatPanelProvider.");
  return chatPanelState;
}

/**
 * Whether the chat panel is open, with ⌘J to toggle it. It starts closed on every screen size.
 */
export function useChatPanelState(): ChatPanelState {
  const [isChatPanelOpen, setChatPanelOpen] = useState(false);

  const toggleChatPanel = useCallback(() => setChatPanelOpen(!isChatPanelOpen), [isChatPanelOpen]);

  useEffect(() => {
    function toggleOnShortcut(event: KeyboardEvent) {
      if (event.key !== "j" || !(event.metaKey || event.ctrlKey)) return;
      event.preventDefault();
      toggleChatPanel();
    }
    window.addEventListener("keydown", toggleOnShortcut);
    return () => window.removeEventListener("keydown", toggleOnShortcut);
  }, [toggleChatPanel]);

  return useMemo(() => ({ isChatPanelOpen, setChatPanelOpen, toggleChatPanel }), [isChatPanelOpen, toggleChatPanel]);
}
