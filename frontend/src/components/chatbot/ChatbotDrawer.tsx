"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowClockwise,
  ArrowCounterClockwise,
  ChatCircleText,
  PaperPlaneTilt,
  WarningCircle,
  X,
} from "@phosphor-icons/react";
import { ChatbotMessCard } from "@/components/chatbot/ChatbotMessCard";
import type {
  ChatbotConversationMessage,
  ChatbotRetryState,
} from "@/types/chatbot";

export const STARTER_QUICK_REPLIES = [
  "Veg thali under ₹90",
  "Best Effective Price nearby",
  "Open messes right now",
  "Highest rated veg mess",
] as const;

interface ChatbotDrawerProps {
  open: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onSend: (text: string) => void;
  onRetry: () => void;
  messages: ChatbotConversationMessage[];
  isSending: boolean;
  retryState: ChatbotRetryState | null;
  locality: string;
  hasGpsCoords: boolean;
}

export function ChatbotDrawer({
  open,
  onClose,
  onNewChat,
  onSend,
  onRetry,
  messages,
  isSending,
  retryState,
  locality,
  hasGpsCoords,
}: ChatbotDrawerProps) {
  const [draft, setDraft] = useState("");
  const [isMobile, setIsMobile] = useState(false);

  const panelRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(max-width: 767px)");
    const update = () => setIsMobile(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => {
      inputRef.current?.focus({ preventScroll: true });
    }, 30);
    return () => window.clearTimeout(timer);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key === "Tab" && isMobile && panelRef.current) {
        const focusable = panelRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])',
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open, isMobile, onClose]);

  useEffect(() => {
    if (!open) return;
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [open, messages.length, isSending, retryState]);

  if (!open) return null;

  const canSend = draft.trim().length > 0 && !isSending;
  const canReset = !isSending && (messages.length > 0 || retryState !== null);

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = draft.trim();
    if (!cleaned || isSending) return;
    setDraft("");
    onSend(cleaned);
  }

  function handleQuickReply(chipText: string) {
    if (isSending) return;
    setDraft("");
    onSend(chipText);
  }

  function handleNewChatClick() {
    if (isSending) return;
    setDraft("");
    onNewChat();
    inputRef.current?.focus({ preventScroll: true });
  }

  function handleCardNavigate() {
    if (isMobile) {
      onClose();
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/45 backdrop-blur-[1px] md:pointer-events-none md:items-end md:justify-end md:bg-transparent md:backdrop-blur-none"
      onClick={(event) => {
        if (isMobile && event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal={isMobile ? "true" : undefined}
        aria-label="NearBite discovery assistant"
        className="pointer-events-auto flex h-[min(92dvh,720px)] max-h-[100dvh] w-full flex-col overflow-hidden rounded-t-2xl border border-border bg-surface shadow-warm-md md:mb-[var(--chatbot-desktop-bottom-offset)] md:mr-6 md:h-[min(620px,calc(100dvh-7.5rem))] md:w-[400px] md:rounded-2xl"
      >
        {/* Header */}
        <header className="flex shrink-0 items-center justify-between gap-2 border-b border-border bg-surface px-4 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand text-white">
              <ChatCircleText size={19} weight="fill" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <h2 className="truncate text-[15px] font-extrabold leading-tight text-ink">
                NearBite Assistant
              </h2>
              <p className="truncate text-[11px] font-medium text-ink-muted">
                {hasGpsCoords ? "Using current GPS location" : `Near ${locality}`}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              onClick={handleNewChatClick}
              disabled={!canReset}
              aria-label="New chat"
              title="New chat"
              className="inline-flex h-11 items-center gap-1 rounded-xl border border-border bg-surface px-2.5 text-[12px] font-bold text-ink transition-colors hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-45"
            >
              <ArrowCounterClockwise size={15} weight="bold" aria-hidden="true" />
              <span className="hidden sm:inline">New chat</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close assistant"
              className="flex h-11 w-11 items-center justify-center rounded-full bg-surface-muted text-ink transition-colors hover:bg-border"
            >
              <X size={18} weight="bold" aria-hidden="true" />
            </button>
          </div>
        </header>

        {/* Scrollable Message List */}
        <div
          className="min-h-0 flex-1 space-y-3.5 overflow-y-auto overscroll-contain bg-surface-subtle/50 px-4 py-4"
          aria-live="polite"
          aria-relevant="additions"
        >
          {messages.length === 0 && !isSending && !retryState && (
            <div className="space-y-3.5">
              <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
                <p className="text-[14px] font-extrabold text-ink">
                  Find affordable nearby Messes
                </p>
                <p className="mt-1 text-[13px] leading-relaxed text-ink-muted">
                  Ask about Veg, Non-Veg, or Jain Thalis, Effective Prices after
                  Coupons, weekly menus, or Messes open right now.
                </p>
              </div>

              <div>
                <p className="mb-2 text-[11px] font-bold uppercase tracking-wide text-ink-subtle">
                  Try asking
                </p>
                <div className="flex flex-wrap gap-2">
                  {STARTER_QUICK_REPLIES.map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => handleQuickReply(chip)}
                      disabled={isSending}
                      className="min-h-[40px] rounded-xl border border-border bg-surface px-3 py-1.5 text-left text-[12px] font-bold text-ink shadow-warm-sm transition-colors hover:border-brand-border hover:bg-brand-soft hover:text-brand disabled:opacity-50"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {messages.map((msg, index) => {
            const isUser = msg.role === "user";
            const isLatestAssistant =
              !isUser && index === messages.length - 1 && !isSending && !retryState;

            return (
              <div
                key={msg.id}
                className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-[13.5px] leading-relaxed ${
                    isUser
                      ? "rounded-br-sm bg-ink text-white"
                      : "rounded-bl-sm border border-border bg-surface text-ink shadow-warm-sm"
                  }`}
                >
                  <p className="whitespace-pre-wrap break-words">{msg.text}</p>
                  {!isUser && msg.isMockData && (
                    <span className="mt-1.5 inline-flex items-center rounded bg-amber-soft px-1.5 py-0.5 text-[10px] font-bold text-ink">
                      Sample assistant data
                    </span>
                  )}
                </div>

                {!isUser && msg.suggestedMesses && msg.suggestedMesses.length > 0 && (
                  <div className="mt-2 w-full space-y-2">
                    {msg.suggestedMesses.map((mess, messIdx) => (
                      <ChatbotMessCard
                        key={`${msg.id}-${mess.slug ?? mess.id ?? mess.name}-${messIdx}`}
                        mess={mess}
                        onNavigate={handleCardNavigate}
                      />
                    ))}
                  </div>
                )}

                {isLatestAssistant && msg.quickReplies && msg.quickReplies.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {msg.quickReplies.map((replyChip) => (
                      <button
                        key={`${msg.id}-qr-${replyChip}`}
                        type="button"
                        onClick={() => handleQuickReply(replyChip)}
                        disabled={isSending}
                        className="min-h-[40px] rounded-xl border border-border bg-surface px-3 py-1.5 text-left text-[12px] font-bold text-ink transition-colors hover:border-brand-border hover:bg-brand-soft hover:text-brand disabled:opacity-50"
                      >
                        {replyChip}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}

          {isSending && (
            <div className="flex items-start">
              <div
                role="status"
                aria-label="Assistant is typing"
                className="inline-flex items-center gap-1.5 rounded-2xl rounded-bl-sm border border-border bg-surface px-4 py-3 shadow-warm-sm"
              >
                <span className="h-2 w-2 animate-bounce rounded-full bg-ink-subtle [animation-delay:-0.2s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-ink-subtle [animation-delay:-0.1s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-ink-subtle" />
                <span className="sr-only">Searching nearby messes...</span>
              </div>
            </div>
          )}

          {retryState && (
            <div
              role="alert"
              className="rounded-2xl border border-brand-border bg-brand-soft p-3.5 text-ink"
            >
              <div className="flex items-start gap-2">
                <WarningCircle
                  size={18}
                  weight="fill"
                  className="mt-0.5 shrink-0 text-brand"
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] font-bold text-ink">
                    Couldn&apos;t reach the assistant
                  </p>
                  <p className="mt-0.5 text-[12px] leading-relaxed text-ink-muted">
                    {retryState.error}
                  </p>
                  <button
                    type="button"
                    onClick={onRetry}
                    className="mt-2.5 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-brand px-4 text-[12px] font-bold text-white transition-colors hover:bg-brand-dark"
                  >
                    <ArrowClockwise size={14} weight="bold" aria-hidden="true" />
                    <span>Retry</span>
                  </button>
                </div>
              </div>
            </div>
          )}

          <div ref={endRef} />
        </div>

        {/* Keyboard-Safe Input Composer */}
        <form
          onSubmit={handleSubmit}
          className="flex shrink-0 items-center gap-2 border-t border-border bg-surface px-3.5 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-2.5"
        >
          <label htmlFor="chatbot-message-input" className="sr-only">
            Ask about nearby messes, thalis, or coupons
          </label>
          <input
            ref={inputRef}
            id="chatbot-message-input"
            type="text"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            maxLength={1000}
            autoComplete="off"
            enterKeyHint="send"
            placeholder="Ask about veg thalis, coupons, open messes..."
            className="min-h-[44px] min-w-0 flex-1 rounded-xl border border-border bg-surface-subtle px-3.5 text-[14px] font-medium text-ink placeholder:text-ink-subtle transition-colors focus:border-brand focus:bg-surface focus:outline-none"
          />
          <button
            type="submit"
            disabled={!canSend}
            aria-label="Send message"
            className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand text-white transition-colors hover:bg-brand-dark disabled:cursor-not-allowed disabled:bg-surface-muted disabled:text-ink-subtle"
          >
            <PaperPlaneTilt size={18} weight="fill" aria-hidden="true" />
          </button>
        </form>
      </div>
    </div>
  );
}
