"use client";

import { useState } from "react";
import {
  CheckCircle,
  MagnifyingGlass,
  SealCheck,
  XCircle,
} from "@phosphor-icons/react";
import type { AdminMessRecord, VerificationStatus } from "@/types/admin";

interface AdminVerificationPanelProps {
  messes: AdminMessRecord[];
  onVerify: (
    messId: number,
    status: "approved" | "rejected",
    notes?: string,
  ) => Promise<void>;
}

const STATUS_BADGE: Record<VerificationStatus, string> = {
  approved: "bg-veg-soft text-veg border-veg/20",
  pending: "bg-amber-soft text-amber border-amber/30",
  rejected: "bg-terracotta-soft text-terracotta border-terracotta-border",
};

export function AdminVerificationPanel({
  messes,
  onVerify,
}: AdminVerificationPanelProps) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<VerificationStatus | "all">("all");
  const [notesById, setNotesById] = useState<Record<number, string>>({});
  const [busyId, setBusyId] = useState<number | null>(null);

  const filtered = messes.filter((m) => {
    if (statusFilter !== "all" && m.verification_status !== statusFilter) {
      return false;
    }
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        m.name.toLowerCase().includes(q) ||
        m.locality.toLowerCase().includes(q) ||
        m.owner_name.toLowerCase().includes(q)
      );
    }
    return true;
  });

  async function handleAction(messId: number, status: "approved" | "rejected") {
    setBusyId(messId);
    try {
      await onVerify(messId, status, notesById[messId]?.trim() || undefined);
      setNotesById((prev) => ({ ...prev, [messId]: "" }));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-xs">
          <MagnifyingGlass
            size={15}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search mess, locality, or owner..."
            aria-label="Search regional messes"
            className="w-full rounded-full border border-border bg-surface py-2 pl-9 pr-3 text-xs text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(["all", "pending", "approved", "rejected"] as const).map((st) => (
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
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
          No messes match the current filters inside this Region.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((mess) => (
            <article
              key={mess.id}
              className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
            >
              <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-bold text-ink-display">{mess.name}</h3>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_BADGE[mess.verification_status]}`}
                    >
                      {mess.is_verified && <SealCheck size={12} weight="fill" aria-hidden="true" />}
                      {mess.verification_status}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        mess.is_open
                          ? "bg-veg-soft text-veg"
                          : "bg-surface-warm text-ink-muted"
                      }`}
                    >
                      {mess.is_open ? "Open" : "Closed"}
                    </span>
                  </div>
                  <p className="text-xs text-ink-muted tabular-nums">
                    {mess.locality} · {mess.distance_km.toFixed(1)} km from center · Owner:{" "}
                    <span className="font-semibold text-ink">{mess.owner_name}</span> (
                    {mess.owner_email})
                  </p>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 pt-1 text-xs text-ink-subtle tabular-nums">
                    <span>{mess.thali_count} thali(s)</span>
                    <span>
                      Effective:{" "}
                      <strong className="text-ink">
                        {mess.lowest_effective_price !== null
                          ? `₹${Math.round(mess.lowest_effective_price)}`
                          : "—"}
                      </strong>
                    </span>
                    <span>
                      Rating:{" "}
                      <strong className="text-ink">
                        {mess.review_count > 0 ? mess.avg_rating.toFixed(1) : "—"}
                      </strong>{" "}
                      ({mess.review_count})
                    </span>
                    <span>{mess.order_count} orders</span>
                    <span>{mess.visit_count} visits</span>
                    <span>{mess.open_complaint_count} open complaint(s)</span>
                  </div>
                </div>

                <div className="flex flex-col gap-2 sm:flex-row sm:items-center lg:w-[400px] lg:flex-col lg:items-stretch">
                  <input
                    type="text"
                    value={notesById[mess.id] ?? ""}
                    onChange={(e) =>
                      setNotesById((prev) => ({ ...prev, [mess.id]: e.target.value }))
                    }
                    placeholder="Optional inspection note (saved in AuditLog)"
                    aria-label={`Verification note for ${mess.name}`}
                    className="w-full rounded-xl border border-border bg-canvas px-3 py-1.5 text-xs text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={busyId === mess.id || mess.verification_status === "approved"}
                      onClick={() => void handleAction(mess.id, "approved")}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-full bg-veg px-3 py-1.5 text-xs font-bold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
                    >
                      <CheckCircle size={14} weight="fill" aria-hidden="true" />
                      Approve
                    </button>
                    <button
                      type="button"
                      disabled={busyId === mess.id || mess.verification_status === "rejected"}
                      onClick={() => void handleAction(mess.id, "rejected")}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-full border border-terracotta-border bg-terracotta-soft px-3 py-1.5 text-xs font-bold text-terracotta transition hover:bg-terracotta hover:text-white disabled:cursor-not-allowed disabled:opacity-45"
                    >
                      <XCircle size={14} weight="fill" aria-hidden="true" />
                      Reject
                    </button>
                  </div>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
