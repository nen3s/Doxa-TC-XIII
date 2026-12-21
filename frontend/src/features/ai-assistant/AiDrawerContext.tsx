import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import type { AICitation } from "@/api/types";

interface AiDrawerContextValue {
  open: boolean;
  setOpen: (open: boolean) => void;
  toggle: () => void;
  activeOfferId: string | null;
  setActiveOfferId: (id: string | null) => void;
  initialPrompt: string | null;
  openWithPrompt: (prompt: string, offerId?: string | null) => void;
  clearInitialPrompt: () => void;
  highlightedCitation: AICitation | null;
  selectCitation: (citation: AICitation | null) => void;
}

const AiDrawerContext = createContext<AiDrawerContextValue | null>(null);

export function AiDrawerProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [activeOfferId, setActiveOfferId] = useState<string | null>("off-1");
  const [initialPrompt, setInitialPrompt] = useState<string | null>(null);
  const [highlightedCitation, setHighlightedCitation] = useState<AICitation | null>(null);

  const toggle = useCallback(() => setOpen((prev) => !prev), []);
  const openWithPrompt = useCallback((prompt: string, offerId?: string | null) => {
    if (offerId !== undefined) setActiveOfferId(offerId);
    setInitialPrompt(prompt);
    setOpen(true);
  }, []);
  const clearInitialPrompt = useCallback(() => setInitialPrompt(null), []);
  const selectCitation = useCallback((citation: AICitation | null) => {
    setHighlightedCitation(citation);
  }, []);

  return (
    <AiDrawerContext.Provider
      value={{
        open,
        setOpen,
        toggle,
        activeOfferId,
        setActiveOfferId,
        initialPrompt,
        openWithPrompt,
        clearInitialPrompt,
        highlightedCitation,
        selectCitation,
      }}
    >
      {children}
    </AiDrawerContext.Provider>
  );
}

export function useAiDrawer() {
  const ctx = useContext(AiDrawerContext);
  if (!ctx) throw new Error("useAiDrawer must be used inside AiDrawerProvider");
  return ctx;
}
