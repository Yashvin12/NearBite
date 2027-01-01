"use client";

import { useRef, useState } from "react";
import {
  Camera,
  CheckCircle,
  Microphone,
  PaperPlaneRight,
  Sparkle,
  WarningCircle,
} from "@phosphor-icons/react";
import {
  submitOwnerAIOCR,
  submitOwnerAIText,
  submitOwnerAIVoice,
} from "@/lib/api";
import type { AICommandResponse } from "@/types/owner";

const EXAMPLE_COMMANDS = [
  { label: "EN Price", text: "Set special thali price to ₹95" },
  { label: "EN Coupon", text: "Create coupon SAVE15 for 15% off min 80 max 25" },
  { label: "HI Menu", text: "Menu mein Dal Tadka add karo" },
  { label: "MR Price", text: "स्पेशल थाळीची किंमत ९० रुपये करा" },
  { label: "EN Sales", text: "What were my weekly sales?" },
  { label: "MR Top Thali", text: "सर्वात जास्त ऑर्डर झालेली थाळी कोणती?" },
];

export function OwnerAIAssistantPanel({
  token,
  messId,
  messName,
  onProposalCreated,
}: {
  token: string;
  messId: number;
  messName: string;
  onProposalCreated: (result: AICommandResponse) => void;
}) {
  const [text, setText] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<AICommandResponse | null>(null);
  const voiceInputRef = useRef<HTMLInputElement | null>(null);
  const ocrInputRef = useRef<HTMLInputElement | null>(null);

  async function runTextCommand(commandText: string) {
    const trimmed = commandText.trim();
    if (!trimmed) return;
    setIsSending(true);
    setError(null);
    try {
      const result = await submitOwnerAIText(token, { mess_id: messId, text: trimmed });
      setLastResult(result);
      setText("");
      if (result.proposal) {
        onProposalCreated(result);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process AI command");
    } finally {
      setIsSending(false);
    }
  }

  async function handleVoiceUpload(file: File | undefined) {
    if (!file) return;
    setIsSending(true);
    setError(null);
    try {
      const result = await submitOwnerAIVoice(token, messId, file);
      setLastResult(result);
      if (result.proposal) {
        onProposalCreated(result);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice upload failed");
    } finally {
      setIsSending(false);
      if (voiceInputRef.current) voiceInputRef.current.value = "";
    }
  }

  async function handleOcrUpload(file: File | undefined) {
    if (!file) return;
    setIsSending(true);
    setError(null);
    try {
      const result = await submitOwnerAIOCR(token, messId, file);
      setLastResult(result);
      if (result.proposal) {
        onProposalCreated(result);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Menu scan failed");
    } finally {
      setIsSending(false);
      if (ocrInputRef.current) ocrInputRef.current.value = "";
    }
  }

  return (
    <section
      aria-label="AI Command Assistant"
      className="rounded-2xl border border-terracotta-border bg-surface p-5 shadow-warm-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="inline-flex items-center gap-1.5 rounded-full bg-terracotta-soft px-3 py-1 text-[11px] font-bold uppercase tracking-wide text-terracotta">
            <Sparkle size={13} weight="fill" aria-hidden="true" />
            AI Command Assistant
          </p>
          <h2 className="mt-2 text-lg font-bold text-ink-display">
            Update {messName} in English, Hindi, or Marathi
          </h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            Every mutation becomes a reviewable Change Proposal before going live.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={voiceInputRef}
            type="file"
            accept=".wav,.mp3,.m4a,.webm,audio/*"
            className="sr-only"
            aria-label="Upload voice command audio"
            onChange={(e) => void handleVoiceUpload(e.target.files?.[0])}
          />
          <button
            type="button"
            disabled={isSending}
            onClick={() => voiceInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-full border border-border-strong bg-surface-warm px-3.5 py-2 text-xs font-semibold text-ink transition hover:border-terracotta hover:text-terracotta disabled:opacity-50"
          >
            <Microphone size={15} weight="fill" aria-hidden="true" />
            Voice (.wav/.mp3)
          </button>

          <input
            ref={ocrInputRef}
            type="file"
            accept=".png,.jpg,.jpeg,.webp,.pdf,image/*,application/pdf"
            className="sr-only"
            aria-label="Upload menu image or PDF for OCR"
            onChange={(e) => void handleOcrUpload(e.target.files?.[0])}
          />
          <button
            type="button"
            disabled={isSending}
            onClick={() => ocrInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-full border border-border-strong bg-surface-warm px-3.5 py-2 text-xs font-semibold text-ink transition hover:border-terracotta hover:text-terracotta disabled:opacity-50"
          >
            <Camera size={15} weight="fill" aria-hidden="true" />
            Scan Menu (OCR)
          </button>
        </div>
      </div>

      <form
        className="mt-4 flex flex-col gap-2 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault();
          void runTextCommand(text);
        }}
      >
        <label htmlFor="owner-ai-command-input" className="sr-only">
          AI Command text
        </label>
        <input
          id="owner-ai-command-input"
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. Set special thali price to ₹90, or आज मेस बंद ठेवा"
          disabled={isSending}
          className="flex-1 rounded-xl border border-border-strong bg-canvas px-4 py-2.5 text-sm text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={isSending || !text.trim()}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-terracotta px-5 py-2.5 text-sm font-bold text-white shadow-cta transition hover:bg-terracotta-dark disabled:cursor-not-allowed disabled:opacity-50"
        >
          <PaperPlaneRight size={16} weight="fill" aria-hidden="true" />
          {isSending ? "Parsing…" : "Run Command"}
        </button>
      </form>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {EXAMPLE_COMMANDS.map((example) => (
          <button
            key={example.label}
            type="button"
            disabled={isSending}
            onClick={() => setText(example.text)}
            className="rounded-full border border-border bg-canvas px-2.5 py-1 text-[11px] font-medium text-ink-muted transition hover:border-terracotta-border hover:bg-terracotta-soft hover:text-terracotta disabled:opacity-50"
          >
            <span className="font-mono font-bold">{example.label}:</span> {example.text}
          </button>
        ))}
      </div>

      {error && (
        <div
          role="alert"
          className="mt-3 flex items-center gap-2 rounded-xl border border-terracotta-border bg-terracotta-soft px-3.5 py-2.5 text-xs font-semibold text-terracotta"
        >
          <WarningCircle size={16} weight="fill" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {lastResult && (
        <div className="mt-4 rounded-xl border border-border bg-canvas p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-veg-soft px-2.5 py-0.5 font-bold text-veg">
                <CheckCircle size={13} weight="fill" aria-hidden="true" />
                {lastResult.is_mutation ? "Proposal queued" : "Live answer"}
              </span>
              <span className="font-mono text-[11px] text-ink-muted">
                {lastResult.detected_action}
              </span>
              <span className="rounded-full bg-surface-warm px-2 py-0.5 text-[10px] font-semibold uppercase text-ink-muted">
                {lastResult.source_type} · {lastResult.language}
              </span>
            </div>
            <span className="font-mono text-[11px] text-ink-subtle tabular-nums">
              {Math.round(lastResult.confidence * 100)}% conf · {lastResult.provider}
            </span>
          </div>

          {lastResult.answer && (
            <p className="mt-2.5 text-sm font-semibold text-ink">{lastResult.answer}</p>
          )}

          {lastResult.proposal && (
            <p className="mt-2 text-xs text-ink-muted">
              Created Change Proposal{" "}
              <span className="font-mono font-bold text-ink">#{lastResult.proposal.id}</span>{" "}
              awaiting your approval below. Live menus and prices were{" "}
              <span className="font-semibold text-ink">not modified</span>.
            </p>
          )}

          {lastResult.uncertainty_flags.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {lastResult.uncertainty_flags.map((flag) => (
                <span
                  key={flag}
                  className="inline-flex items-center gap-1 rounded-full bg-amber-soft px-2.5 py-0.5 font-mono text-[10px] font-semibold text-amber"
                >
                  <WarningCircle size={12} weight="fill" aria-hidden="true" />
                  {flag}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
