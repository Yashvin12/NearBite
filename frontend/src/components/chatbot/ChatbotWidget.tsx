"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { ChatCircleText } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { useNearBite } from "@/components/NearBiteProvider";
import { ChatbotDrawer } from "@/components/chatbot/ChatbotDrawer";
import { ApiError, sendChatbotMessage } from "@/lib/api";
import type {
  ChatbotConversationMessage,
  ChatbotRetryState,
} from "@/types/chatbot";

const STORAGE_SESSION_KEY = "nearbite_chatbot_session_v1";
const STORAGE_MESSAGES_KEY = "nearbite_chatbot_messages_v1";
const MAX_STORED_MESSAGES = 50;
const HIDDEN_ROUTE_PREFIXES = ["/auth", "/owner", "/admin"] as const;

function createMessageId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function readStoredSessionId(): string | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_SESSION_KEY);
    return raw && raw.trim().length > 0 ? raw.trim() : null;
  } catch {
    return null;
  }
}

function writeStoredSessionId(sessionId: string | null): void {
  try {
    if (sessionId) {
      window.localStorage.setItem(STORAGE_SESSION_KEY, sessionId);
    } else {
      window.localStorage.removeItem(STORAGE_SESSION_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browsing modes
  }
}

function readStoredMessages(): ChatbotConversationMessage[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_MESSAGES_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((entry): entry is ChatbotConversationMessage => {
        if (typeof entry !== "object" || entry === null) return false;
        const candidate = entry as Record<string, unknown>;
        return (
          typeof candidate.id === "string" &&
          (candidate.role === "user" || candidate.role === "assistant") &&
          typeof candidate.text === "string" &&
          typeof candidate.createdAt === "string"
        );
      })
      .slice(-MAX_STORED_MESSAGES);
  } catch {
    return [];
  }
}

function writeStoredMessages(messages: ChatbotConversationMessage[]): void {
  try {
    if (messages.length === 0) {
      window.localStorage.removeItem(STORAGE_MESSAGES_KEY);
    } else {
      window.localStorage.setItem(
        STORAGE_MESSAGES_KEY,
        JSON.stringify(messages.slice(-MAX_STORED_MESSAGES)),
      );
    }
  } catch {
    // Ignore storage errors in restricted browsing modes
  }
}

function formatChatbotError(err: unknown): { message: string; status?: number } {
  if (typeof navigator !== "undefined" && !navigator.onLine) {
    return {
      message: "You appear to be offline. Reconnect and try again.",
    };
  }
  if (err instanceof ApiError) {
    if (err.status === 504) {
      return {
        message: "The assistant took too long to respond (504). Please retry.",
        status: 504,
      };
    }
    if (err.status === 502) {
      return {
        message: "The assistant service is temporarily unavailable (502). Please retry.",
        status: 502,
      };
    }
    return { message: err.message, status: err.status };
  }
  if (err instanceof TypeError) {
    return {
      message: "Network error while contacting NearBite. Please check your connection and retry.",
    };
  }
  return {
    message: err instanceof Error ? err.message : "Something went wrong. Please retry.",
  };
}

export function ChatbotWidget() {
  const pathname = usePathname();
  const { token } = useAuth();
  const { locality, userCoords } = useNearBite();

  const [open, setOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatbotConversationMessage[]>([]);
  const [isSending, setIsSending] = useState(false);
  const [retryState, setRetryState] = useState<ChatbotRetryState | null>(null);

  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const wasOpenRef = useRef(false);

  const isHiddenRoute = HIDDEN_ROUTE_PREFIXES.some((prefix) =>
    pathname.startsWith(prefix),
  );

  useEffect(() => {
    setSessionId(readStoredSessionId());
    setMessages(readStoredMessages());
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    writeStoredSessionId(sessionId);
  }, [hydrated, sessionId]);

  useEffect(() => {
    if (!hydrated) return;
    writeStoredMessages(messages);
  }, [hydrated, messages]);

  useEffect(() => {
    if (wasOpenRef.current && !open) {
      launcherRef.current?.focus({ preventScroll: true });
    }
    wasOpenRef.current = open;
  }, [open]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const dispatchMessage = useCallback(
    async (text: string, options?: { isRetry?: boolean }) => {
      const cleaned = text.trim();
      if (!cleaned) return;

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setRetryState(null);
      setIsSending(true);

      if (!options?.isRetry) {
        const userMessage: ChatbotConversationMessage = {
          id: createMessageId("user"),
          role: "user",
          text: cleaned,
          createdAt: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, userMessage].slice(-MAX_STORED_MESSAGES));
      }

      try {
        const response = await sendChatbotMessage(
          {
            message: cleaned,
            session_id: sessionId ?? undefined,
            locality: locality || undefined,
            lat: userCoords?.lat,
            lng: userCoords?.lng,
          },
          token,
          controller.signal,
        );

        if (controller.signal.aborted) return;

        if (response.session_id) {
          setSessionId(response.session_id);
        }

        const assistantMessage: ChatbotConversationMessage = {
          id: createMessageId("assistant"),
          role: "assistant",
          text: response.reply,
          createdAt: new Date().toISOString(),
          suggestedMesses: response.suggested_messes,
          quickReplies: response.quick_replies,
          isMockData: response.is_mock_data,
          responseType: response.response_type,
          source: response.source,
        };
        setMessages((prev) => [...prev, assistantMessage].slice(-MAX_STORED_MESSAGES));
      } catch (err: unknown) {
        if (controller.signal.aborted) return;
        const formatted = formatChatbotError(err);
        setRetryState({
          message: cleaned,
          error: formatted.message,
          status: formatted.status,
        });
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          setIsSending(false);
        }
      }
    },
    [sessionId, locality, userCoords, token],
  );

  const handleSend = useCallback(
    (text: string) => {
      if (isSending) return;
      void dispatchMessage(text);
    },
    [isSending, dispatchMessage],
  );

  const handleRetry = useCallback(() => {
    if (isSending || !retryState) return;
    void dispatchMessage(retryState.message, { isRetry: true });
  }, [isSending, retryState, dispatchMessage]);

  const handleNewChat = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsSending(false);
    setRetryState(null);
    setSessionId(null);
    setMessages([]);
    writeStoredSessionId(null);
    writeStoredMessages([]);
  }, []);

  if (isHiddenRoute) return null;

  return (
    <>
      {!open && (
        <button
          ref={launcherRef}
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open NearBite discovery assistant"
          aria-expanded={open}
          className="fixed bottom-[var(--chatbot-bottom-offset)] right-4 z-[35] inline-flex h-12 min-w-12 items-center justify-center gap-2 rounded-full bg-brand px-3 text-white shadow-cta transition-all hover:bg-brand-dark focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 md:bottom-[var(--chatbot-desktop-bottom-offset)] md:right-6 md:px-4"
        >
          <ChatCircleText size={22} weight="fill" aria-hidden="true" />
          <span className="hidden text-[13px] font-bold tracking-tight whitespace-nowrap md:inline">
            Ask NearBite
          </span>
        </button>
      )}

      <ChatbotDrawer
        open={open}
        onClose={() => setOpen(false)}
        onNewChat={handleNewChat}
        onSend={handleSend}
        onRetry={handleRetry}
        messages={messages}
        isSending={isSending}
        retryState={retryState}
        locality={locality}
        hasGpsCoords={userCoords !== null}
      />
    </>
  );
}
