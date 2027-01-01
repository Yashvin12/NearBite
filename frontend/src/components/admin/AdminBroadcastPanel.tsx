"use client";

import { useState } from "react";
import { DownloadSimple, Megaphone, PaperPlaneRight } from "@phosphor-icons/react";
import type { AdminMessRecord } from "@/types/admin";

interface AdminBroadcastPanelProps {
  regionName: string;
  messes: AdminMessRecord[];
  onBroadcast: (input: {
    title: string;
    body: string;
    verified_only: boolean;
    owner_ids?: number[];
  }) => Promise<void>;
  onExport: (format: "json" | "csv") => Promise<void>;
}

export function AdminBroadcastPanel({
  regionName,
  messes,
  onBroadcast,
  onExport,
}: AdminBroadcastPanelProps) {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [selectedOwnerIds, setSelectedOwnerIds] = useState<number[]>([]);
  const [sending, setSending] = useState(false);
  const [exporting, setExporting] = useState<"json" | "csv" | null>(null);

  const uniqueOwners = Array.from(
    new Map(
      messes.map((m) => [
        m.owner_id,
        { owner_id: m.owner_id, name: m.owner_name, email: m.owner_email, mess: m.name },
      ]),
    ).values(),
  );

  function toggleOwner(ownerId: number) {
    setSelectedOwnerIds((prev) =>
      prev.includes(ownerId) ? prev.filter((id) => id !== ownerId) : [...prev, ownerId],
    );
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!title.trim() || !body.trim()) return;
    setSending(true);
    try {
      await onBroadcast({
        title: title.trim(),
        body: body.trim(),
        verified_only: verifiedOnly,
        owner_ids: selectedOwnerIds.length > 0 ? selectedOwnerIds : undefined,
      });
      setTitle("");
      setBody("");
      setSelectedOwnerIds([]);
    } finally {
      setSending(false);
    }
  }

  async function handleExport(fmt: "json" | "csv") {
    setExporting(fmt);
    try {
      await onExport(fmt);
    } finally {
      setExporting(null);
    }
  }

  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="space-y-4 rounded-2xl border border-border bg-surface p-5 shadow-warm-sm lg:col-span-2"
      >
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-terracotta-soft text-terracotta">
            <Megaphone size={18} weight="fill" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-bold text-ink-display">
              Broadcast Notification to Mess Owners
            </h2>
            <p className="text-xs text-ink-muted">
              Sends directly to Mess Owners operating inside {regionName}
            </p>
          </div>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="broadcast-title"
            className="text-xs font-semibold text-ink-display"
          >
            Notification Title
          </label>
          <input
            id="broadcast-title"
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Hygiene Inspection Schedule This Friday"
            className="w-full rounded-xl border border-border bg-canvas px-3.5 py-2 text-sm text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
          />
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="broadcast-body"
            className="text-xs font-semibold text-ink-display"
          >
            Message Body
          </label>
          <textarea
            id="broadcast-body"
            rows={4}
            required
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder="Share policy reminders, affordability guidance, or upcoming audit instructions..."
            className="w-full rounded-xl border border-border bg-canvas px-3.5 py-2 text-sm text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
          />
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-ink">
          <input
            type="checkbox"
            checked={verifiedOnly}
            onChange={(e) => setVerifiedOnly(e.target.checked)}
            className="h-4 w-4 rounded border-border-strong text-terracotta focus:ring-terracotta"
          />
          Target verified Mess Owners only
        </label>

        {uniqueOwners.length > 0 && (
          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
              Optional: Select Specific Owners (defaults to all in region)
            </p>
            <div className="flex flex-wrap gap-2">
              {uniqueOwners.map((owner) => {
                const active = selectedOwnerIds.includes(owner.owner_id);
                return (
                  <button
                    key={owner.owner_id}
                    type="button"
                    onClick={() => toggleOwner(owner.owner_id)}
                    className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                      active
                        ? "border-terracotta bg-terracotta text-white"
                        : "border-border bg-canvas text-ink-muted hover:border-border-strong"
                    }`}
                  >
                    {owner.name} ({owner.mess})
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={sending || !title.trim() || !body.trim()}
          className="inline-flex items-center gap-2 rounded-full bg-terracotta px-5 py-2.5 text-xs font-bold text-white shadow-cta transition hover:bg-terracotta-dark disabled:cursor-not-allowed disabled:opacity-50"
        >
          <PaperPlaneRight size={15} weight="fill" aria-hidden="true" />
          {sending ? "Sending broadcast..." : "Send Broadcast"}
        </button>
      </form>

      <div className="space-y-4 rounded-2xl border border-border bg-surface p-5 shadow-warm-sm">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-veg-soft text-veg">
            <DownloadSimple size={18} weight="bold" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-bold text-ink-display">
              Regional Report Export
            </h2>
            <p className="text-xs text-ink-muted">
              Download verified KPIs, messes, complaints & anomalies
            </p>
          </div>
        </div>

        <p className="text-xs leading-relaxed text-ink-muted">
          Exports are generated live from relational database rows strictly inside{" "}
          <strong className="text-ink">{regionName}</strong>. CSV includes one row per
          mess with pricing, verification, complaint, and anomaly metrics; JSON includes
          all 5 KPI groups and Underserved Areas.
        </p>

        <div className="flex flex-col gap-2.5 pt-2">
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("csv")}
            className="inline-flex items-center justify-center gap-2 rounded-full bg-veg px-4 py-2.5 text-xs font-bold text-white transition hover:opacity-90 disabled:opacity-50"
          >
            <DownloadSimple size={15} weight="bold" aria-hidden="true" />
            {exporting === "csv" ? "Generating CSV..." : "Download CSV Report"}
          </button>
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("json")}
            className="inline-flex items-center justify-center gap-2 rounded-full border border-terracotta-border bg-terracotta-soft px-4 py-2.5 text-xs font-bold text-terracotta transition hover:bg-terracotta hover:text-white disabled:opacity-50"
          >
            <DownloadSimple size={15} weight="bold" aria-hidden="true" />
            {exporting === "json" ? "Generating JSON..." : "Download JSON Report"}
          </button>
        </div>
      </div>
    </div>
  );
}
