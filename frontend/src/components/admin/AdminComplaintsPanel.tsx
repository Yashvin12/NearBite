"use client";

import { useState } from "react";
import { CheckCircle, ChatText, MagnifyingGlass } from "@phosphor-icons/react";
import type { AdminComplaintRecord, AdminComplaintStatus } from "@/types/admin";

interface AdminComplaintsPanelProps {
  complaints: AdminComplaintRecord[];
  onUpdate: (
    complaintId: number,
    status: AdminComplaintStatus,
    adminNotes?: string,
  ) => Promise<void>;
}

const STATUS_STYLE: Record<AdminComplaintStatus, string> = {
  open: "bg-terracotta-soft text-terracotta border-terracotta-border",
  investigating: "bg-amber-soft text-amber border-amber/30",
  resolved: "bg-veg-soft text-veg border-veg/25",
  dismissed: "bg-surface-warm text-ink-muted border-border",
};

export function AdminComplaintsPanel({
  complaints,
  onUpdate,
}: AdminComplaintsPanelProps) {
  const [statusFilter, setStatusFilter] = useState<AdminComplaintStatus | "all">("all");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [notesById, setNotesById] = useState<Record<number, string>>({});
  const [statusById, setStatusById] = useState<Record<number, AdminComplaintStatus>>({});
  const [busyId, setBusyId] = useState<number | null>(null);

  const categories = Array.from(
    new Set(complaints.map((c) => c.category.toLowerCase())),
  ).sort();

  const filtered = complaints.filter((c) => {
    if (statusFilter !== "all" && c.status !== statusFilter) return false;
    if (categoryFilter && c.category.toLowerCase() !== categoryFilter) return false;
    return true;
  });

  async function handleSave(comp: AdminComplaintRecord) {
    setBusyId(comp.id);
    try {
      const nextStatus = statusById[comp.id] ?? comp.status;
      const nextNotes = notesById[comp.id] ?? comp.admin_notes ?? "";
      await onUpdate(comp.id, nextStatus, nextNotes);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-1.5">
          {(["all", "open", "investigating", "resolved", "dismissed"] as const).map(
            (st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`rounded-full border px-3 py-1.5 text-xs font-semibold capitalize transition ${
                  statusFilter === st
                    ? "border-terracotta bg-terracotta text-white"
                    : "border-border bg-surface text-ink-muted hover:border-border-strong"
                }`}
              >
                {st}
              </button>
            ),
          )}
        </div>
        <div className="relative flex items-center gap-2">
          <MagnifyingGlass
            size={14}
            className="text-ink-muted"
            aria-hidden="true"
          />
          <select
            aria-label="Filter complaints by category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-full border border-border bg-surface px-3 py-1.5 text-xs font-medium text-ink focus:border-terracotta focus:outline-none"
          >
            <option value="">All categories</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat.charAt(0).toUpperCase() + cat.slice(1)}
              </option>
            ))}
          </select>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
          No Complaints match the selected filters in this Region.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((comp) => {
            const draftStatus = statusById[comp.id] ?? comp.status;
            const draftNotes = notesById[comp.id] ?? comp.admin_notes ?? "";
            return (
              <article
                key={comp.id}
                className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
              >
                <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-ink-muted">
                        #{comp.id}
                      </span>
                      <h3 className="text-sm font-bold text-ink-display">
                        {comp.mess_name}
                      </h3>
                      <span className="rounded-full bg-surface-warm px-2 py-0.5 text-[10px] font-bold uppercase text-ink-muted">
                        {comp.category}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${STATUS_STYLE[comp.status]}`}
                      >
                        {comp.status}
                      </span>
                    </div>
                    <p className="text-xs text-ink">{comp.description}</p>
                    <p className="text-[11px] text-ink-muted">
                      Lodged by <span className="font-semibold">{comp.customer_name}</span> ·{" "}
                      {comp.mess_locality} ·{" "}
                      {new Date(comp.created_at).toLocaleString("en-IN")}
                    </p>
                    {comp.owner_response && (
                      <div className="mt-2 flex items-start gap-2 rounded-xl bg-surface-warm/70 p-2.5 text-xs text-ink">
                        <ChatText
                          size={14}
                          weight="fill"
                          className="mt-0.5 shrink-0 text-terracotta"
                          aria-hidden="true"
                        />
                        <div>
                          <span className="font-bold">Mess Owner response:</span>{" "}
                          {comp.owner_response}
                        </div>
                      </div>
                    )}
                    {comp.resolved_at && (
                      <p className="text-[11px] font-semibold text-veg">
                        Closed on {new Date(comp.resolved_at).toLocaleString("en-IN")}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-col gap-2 lg:w-[340px] lg:shrink-0">
                    <div className="flex gap-2">
                      <select
                        aria-label={`Status for complaint ${comp.id}`}
                        value={draftStatus}
                        onChange={(e) =>
                          setStatusById((prev) => ({
                            ...prev,
                            [comp.id]: e.target.value as AdminComplaintStatus,
                          }))
                        }
                        className="flex-1 rounded-xl border border-border bg-canvas px-3 py-1.5 text-xs font-semibold text-ink focus:border-terracotta focus:outline-none"
                      >
                        <option value="open">Open</option>
                        <option value="investigating">Investigating</option>
                        <option value="resolved">Resolved</option>
                        <option value="dismissed">Dismissed</option>
                      </select>
                      <button
                        type="button"
                        disabled={busyId === comp.id}
                        onClick={() => void handleSave(comp)}
                        className="inline-flex items-center gap-1 rounded-full bg-terracotta px-4 py-1.5 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark disabled:opacity-50"
                      >
                        <CheckCircle size={14} weight="fill" aria-hidden="true" />
                        Save
                      </button>
                    </div>
                    <textarea
                      rows={2}
                      value={draftNotes}
                      onChange={(e) =>
                        setNotesById((prev) => ({ ...prev, [comp.id]: e.target.value }))
                      }
                      placeholder="Investigation notes (recorded in AuditLog & shared with parties)"
                      aria-label={`Admin notes for complaint ${comp.id}`}
                      className="w-full rounded-xl border border-border bg-canvas px-3 py-1.5 text-xs text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
                    />
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
