"use client";

import { MeProvider } from "@/components/auth/me-provider";
import { AppSidebar } from "@/components/app-shell/app-sidebar";
import { AppTopbar } from "@/components/app-shell/app-topbar";
import { AskPanel } from "@/components/app-shell/ask-panel";
import { AskProvider } from "@/components/app-shell/ask-provider";
import { ChatPanelProvider } from "@/components/app-shell/chat-panel-provider";
import { OpenAskButton } from "@/components/app-shell/open-ask-button";
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { useChatPanel } from "@/hooks/use-chat-panel";
import { useChatPanelDocks } from "@/hooks/use-chat-panel-docks";
import { ASK_PANEL_MIN_WIDTH, readAskPanelWidth, saveAskPanelWidth } from "@/lib/ask";

/**
 * The app shell, like an editor: a collapsible sidebar on the left, the page in the middle, and the chat panel on
 * the right, which holds Ask. On smaller screens the chat panel slides over the page, and on phones the sidebar
 * does too.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <MeProvider>
      <ChatPanelProvider>
        <AskProvider>
          <SidebarProvider className="h-svh overflow-hidden">
            <AppSidebar />
            <SidebarInset className="min-w-0 overflow-hidden">
              <AppShellPanels>{children}</AppShellPanels>
            </SidebarInset>
          </SidebarProvider>
        </AskProvider>
      </ChatPanelProvider>
    </MeProvider>
  );
}

/**
 * The page and the chat panel. The panel group always renders, so the page keeps its place in the tree and doesn't
 * remount (refetching charts, losing filters) when the screen crosses the docking width. Only the chat part switches
 * between a docked panel and a Sheet.
 */
function AppShellPanels({ children }: { children: React.ReactNode }) {
  const chatPanelDocks = useChatPanelDocks();
  const { isChatPanelOpen, setChatPanelOpen } = useChatPanel();
  const showAskButton = !isChatPanelOpen || !chatPanelDocks;

  return (
    <>
      <ResizablePanelGroup orientation="horizontal" id="app-shell">
        <ResizablePanel id="main" minSize="40" className="min-w-0">
          <AppMainArea showAskButton={showAskButton}>{children}</AppMainArea>
        </ResizablePanel>
        {chatPanelDocks && isChatPanelOpen && (
          <>
            <ResizableHandle withHandle />
            <ResizablePanel
              id="chat"
              // Only rendered once the panel is opened in the browser, so reading storage here is safe.
              defaultSize={readAskPanelWidth()}
              minSize={ASK_PANEL_MIN_WIDTH}
              maxSize="50"
              onResize={(size) => saveAskPanelWidth(size.inPixels)}
            >
              <div className="h-full p-2 pl-1">
                <div className="h-full overflow-hidden rounded-2xl border bg-card shadow-sm">
                  <AskPanel />
                </div>
              </div>
            </ResizablePanel>
          </>
        )}
      </ResizablePanelGroup>
      {!chatPanelDocks && (
        <Sheet open={isChatPanelOpen} onOpenChange={setChatPanelOpen}>
          <SheetContent
            side="right"
            showCloseButton={false}
            className="gap-0 p-0 data-[side=right]:w-full data-[side=right]:sm:max-w-md"
          >
            <SheetTitle className="sr-only">Ask</SheetTitle>
            <SheetDescription className="sr-only">Ask a question about your students.</SheetDescription>
            <AskPanel />
          </SheetContent>
        </Sheet>
      )}
    </>
  );
}

/** The top bar above the scrolling page, and the floating Ask button while the panel is closed. */
function AppMainArea({ children, showAskButton }: { children: React.ReactNode; showAskButton: boolean }) {
  return (
    <div className="relative flex h-full min-w-0 flex-col">
      <AppTopbar />
      <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
      {showAskButton && <OpenAskButton placement="floating" />}
    </div>
  );
}
