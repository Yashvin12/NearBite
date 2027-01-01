"use client";

import { useState } from "react";
import {
  CheckCircle,
  PencilSimple,
  WarningCircle,
  XCircle,
} from "@phosphor-icons/react";
import { approveOwnerProposal, rejectOwnerProposal } from "@/lib/api";
import type { ProposalRecord, ProposalStatus } from "@/types/owner";

function DiffBlock({
  title,
  data,
  tone,
}: {
  title: string;
  data: Record<string, unknown>;
  tone: "before" | "after";
}) {
  return (
    <div
      className={`rounded-xl border p-3 ${
        tone === "after"
          ? "border-veg/25 bg-veg-soft/45"
          : "border-border bg-canvas"
      }`}
    >
      <p className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">
        {title}
      </p>
      <pre className="mt-1.5 overflow-x-auto whitespace-pre-wrap break-words font-mono text-[11px] leading-relaxed text-ink">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}

interface StructuredDraft {
  original_price?: string;
  is_available?: boolean;
  is_open?: boolean;
  code?: string;
  discount_type?: "flat" | "percent";
  discount_value?: string;
  min_order_value?: string;
  expiry_days?: string;
  rawJson: string;
  useRawJson: boolean;
}

function buildInitialDraft(proposal: ProposalRecord): StructuredDraft {
  const p = proposal.payload_json;
  return {
    original_price: p.original_price !== undefined ? String(p.original_price) : "",
    is_available: typeof p.is_available === "boolean" ? p.is_available : true,
    is_open: typeof p.is_open === "boolean" ? p.is_open : false,
    code: typeof p.code === "string" ? p.code : "",
    discount_type: p.discount_type === "percent" ? "percent" : "flat",
    discount_value: p.discount_value !== undefined ? String(p.discount_value) : "",
    min_order_value: p.min_order_value !== undefined ? String(p.min_order_value) : "0",
    expiry_days: p.expiry_days !== undefined ? String(p.expiry_days) : "7",
    rawJson: JSON.stringify(p, null, 2),
    useRawJson: !["set_thali_price", "set_thali_availability", "set_mess_closure", "create_coupon"].includes(
      proposal.detected_action,
    ),
  };
}

function buildEditedPayload(
  proposal: ProposalRecord,
  draft: StructuredDraft,
): Record<string, unknown> {
  if (draft.useRawJson) {
    const parsed: unknown = JSON.parse(draft.rawJson);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error("Edited payload must be a JSON object");
    }
    return parsed as Record<string, unknown>;
  }
  switch (proposal.detected_action) {
    case "set_thali_price":
      return { original_price: Number(draft.original_price) };
    case "set_thali_availability":
      return { is_available: Boolean(draft.is_available) };
    case "set_mess_closure":
      return { is_open: Boolean(draft.is_open) };
    case "create_coupon":
      return {
        code: (draft.code ?? "").trim().toUpperCase(),
        discount_type: draft.discount_type ?? "flat",
        discount_value: Number(draft.discount_value),
        min_order_value: Number(draft.min_order_value || 0),
        expiry_days: Number(draft.expiry_days || 7),
      };
    default:
      return proposal.payload_json;
  }
}

export function OwnerProposalsPanel({
  token,
  proposals,
  onChanged,
}: {
  token: string;
  proposals: ProposalRecord[];
  onChanged: (message: string) => Promise<void> | void;
}) {
  const [filter, setFilter] = useState<"all" | ProposalStatus>("pending");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [draft, setDraft] = useState<StructuredDraft | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const visible =
    filter === "all" ? proposals : proposals.filter((item) => item.status === filter);
  const pendingCount = proposals.filter((item) => item.status === "pending").length;

  async function handleApprove(proposal: ProposalRecord, withEdits: boolean) {
    setBusyId(proposal.id);
    setError(null);
    try {
      const editedPayload =
        withEdits && draft ? buildEditedPayload(proposal, draft) : undefined;
      const res = await approveOwnerProposal(token, proposal.id, editedPayload);
      setEditingId(null);
      setDraft(null);
      await onChanged(
        `Proposal #${proposal.id} approved and recorded in Audit Log #${res.audit_log.id}` +
          (res.notifications_sent > 0
            ? ` (${res.notifications_sent} customer notification${res.notifications_sent === 1 ? "" : "s"} sent)`
            : ""),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setBusyId(null);
    }
  }

  async function handleReject(proposal: ProposalRecord) {
    setBusyId(proposal.id);
    setError(null);
    try {
      await rejectOwnerProposal(token, proposal.id, "Rejected by Mess Owner");
      setEditingId(null);
      setDraft(null);
      await onChanged(`Proposal #${proposal.id} rejected with no live changes.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rejection failed");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-bold text-ink-display">
            Change Proposals
            {pendingCount > 0 && (
              <span className="ml-2 rounded-full bg-terracotta px-2 py-0.5 text-[11px] font-bold text-white tabular-nums">
                {pendingCount} pending
              </span>
            )}
          </h3>
          <p className="text-xs text-ink-muted">
            Inspect before/after diffs, edit extracted fields inline, approve or reject.
          </p>
        </div>

        <div className="flex gap-1.5">
          {(["pending", "approved", "rejected", "all"] as const).map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setFilter(status)}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold capitalize transition ${
                filter === status
                  ? "bg-ink text-white"
                  : "border border-border bg-surface text-ink-muted hover:text-ink"
              }`}
            >
              {status}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-terracotta-border bg-terracotta-soft px-3.5 py-2.5 text-xs font-semibold text-terracotta"
        >
          <WarningCircle size={16} weight="fill" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {visible.length === 0 ? (
        <div className="rounded-2xl border border-border bg-surface p-8 text-center text-sm text-ink-muted">
          No {filter === "all" ? "" : `${filter} `}change proposals yet. Submit an AI Command above to generate one.
        </div>
      ) : (
        <div className="space-y-3">
          {visible.map((proposal) => {
            const isEditing = editingId === proposal.id && draft !== null;
            const isBusy = busyId === proposal.id;
            return (
              <article
                key={proposal.id}
                className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-ink">
                        #{proposal.id}
                      </span>
                      <span className="rounded-full bg-surface-warm px-2.5 py-0.5 font-mono text-[11px] font-semibold text-ink-display">
                        {proposal.detected_action}
                      </span>
                      <span className="rounded-full border border-border px-2 py-0.5 text-[10px] font-semibold uppercase text-ink-muted">
                        {proposal.source_type}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                          proposal.status === "approved"
                            ? "bg-veg-soft text-veg"
                            : proposal.status === "rejected"
                              ? "bg-surface-warm text-ink-muted"
                              : "bg-amber-soft text-amber"
                        }`}
                      >
                        {proposal.status}
                      </span>
                    </div>
                    <p className="mt-1.5 text-sm font-medium text-ink">
                      &ldquo;{proposal.raw_command}&rdquo;
                    </p>
                  </div>
                  <span className="text-[11px] text-ink-subtle tabular-nums">
                    {new Date(proposal.created_at).toLocaleString()}
                  </span>
                </div>

                {proposal.uncertainty_flags_json.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {proposal.uncertainty_flags_json.map((flag) => (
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

                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <DiffBlock title="Before State" data={proposal.before_state_json} tone="before" />
                  <DiffBlock title="Proposed After State" data={proposal.after_state_json} tone="after" />
                </div>

                {isEditing && draft && (
                  <div className="mt-3 space-y-2.5 rounded-xl border border-border-strong bg-canvas p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-ink-display">
                        Edit fields before approving
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          setDraft((prev) =>
                            prev ? { ...prev, useRawJson: !prev.useRawJson } : prev,
                          )
                        }
                        className="text-[11px] font-semibold text-terracotta underline"
                      >
                        {draft.useRawJson ? "Use form fields" : "Edit raw JSON"}
                      </button>
                    </div>

                    {draft.useRawJson ? (
                      <textarea
                        aria-label={`Raw JSON payload for proposal ${proposal.id}`}
                        rows={5}
                        value={draft.rawJson}
                        onChange={(e) =>
                          setDraft((prev) => (prev ? { ...prev, rawJson: e.target.value } : prev))
                        }
                        className="w-full rounded-xl border border-border-strong bg-surface p-3 font-mono text-xs text-ink focus:border-terracotta focus:outline-none"
                      />
                    ) : proposal.detected_action === "set_thali_price" ? (
                      <div className="flex items-center gap-2">
                        <label
                          htmlFor={`edit-price-${proposal.id}`}
                          className="text-xs font-medium text-ink-muted"
                        >
                          New price (₹)
                        </label>
                        <input
                          id={`edit-price-${proposal.id}`}
                          type="number"
                          min={1}
                          value={draft.original_price ?? ""}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev ? { ...prev, original_price: e.target.value } : prev,
                            )
                          }
                          className="w-32 rounded-lg border border-border-strong bg-surface px-3 py-1.5 text-xs text-ink tabular-nums"
                        />
                      </div>
                    ) : proposal.detected_action === "set_thali_availability" ? (
                      <label className="inline-flex items-center gap-2 text-xs font-medium text-ink">
                        <input
                          type="checkbox"
                          checked={Boolean(draft.is_available)}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev ? { ...prev, is_available: e.target.checked } : prev,
                            )
                          }
                        />
                        Mark thali available
                      </label>
                    ) : proposal.detected_action === "set_mess_closure" ? (
                      <label className="inline-flex items-center gap-2 text-xs font-medium text-ink">
                        <input
                          type="checkbox"
                          checked={Boolean(draft.is_open)}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev ? { ...prev, is_open: e.target.checked } : prev,
                            )
                          }
                        />
                        Mess open for orders
                      </label>
                    ) : (
                      <div className="grid gap-2 sm:grid-cols-5">
                        <input
                          type="text"
                          aria-label="Coupon code"
                          value={draft.code ?? ""}
                          onChange={(e) =>
                            setDraft((prev) => (prev ? { ...prev, code: e.target.value } : prev))
                          }
                          placeholder="CODE"
                          className="rounded-lg border border-border-strong bg-surface px-2.5 py-1.5 font-mono text-xs uppercase text-ink"
                        />
                        <select
                          aria-label="Discount type"
                          value={draft.discount_type ?? "flat"}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev
                                ? {
                                    ...prev,
                                    discount_type: e.target.value === "percent" ? "percent" : "flat",
                                  }
                                : prev,
                            )
                          }
                          className="rounded-lg border border-border-strong bg-surface px-2.5 py-1.5 text-xs text-ink"
                        >
                          <option value="flat">Flat ₹</option>
                          <option value="percent">Percent %</option>
                        </select>
                        <input
                          type="number"
                          aria-label="Discount value"
                          min={1}
                          value={draft.discount_value ?? ""}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev ? { ...prev, discount_value: e.target.value } : prev,
                            )
                          }
                          placeholder="Value"
                          className="rounded-lg border border-border-strong bg-surface px-2.5 py-1.5 text-xs text-ink tabular-nums"
                        />
                        <input
                          type="number"
                          aria-label="Minimum order value"
                          min={0}
                          value={draft.min_order_value ?? "0"}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev ? { ...prev, min_order_value: e.target.value } : prev,
                            )
                          }
                          placeholder="Min ₹"
                          className="rounded-lg border border-border-strong bg-surface px-2.5 py-1.5 text-xs text-ink tabular-nums"
                        />
                        <input
                          type="number"
                          aria-label="Expiry days"
                          min={1}
                          max={365}
                          value={draft.expiry_days ?? "7"}
                          onChange={(e) =>
                            setDraft((prev) =>
                              prev ? { ...prev, expiry_days: e.target.value } : prev,
                            )
                          }
                          placeholder="Days"
                          className="rounded-lg border border-border-strong bg-surface px-2.5 py-1.5 text-xs text-ink tabular-nums"
                        />
                      </div>
                    )}
                  </div>
                )}

                {proposal.status === "pending" && (
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    {isEditing ? (
                      <>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleApprove(proposal, true)}
                          className="inline-flex items-center gap-1.5 rounded-full bg-veg px-4 py-2 text-xs font-bold text-white hover:opacity-90 disabled:opacity-50"
                        >
                          <CheckCircle size={15} weight="fill" aria-hidden="true" />
                          Save & Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(null);
                            setDraft(null);
                          }}
                          className="rounded-full border border-border-strong px-4 py-2 text-xs font-semibold text-ink-muted hover:text-ink"
                        >
                          Cancel edit
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleApprove(proposal, false)}
                          className="inline-flex items-center gap-1.5 rounded-full bg-veg px-4 py-2 text-xs font-bold text-white hover:opacity-90 disabled:opacity-50"
                        >
                          <CheckCircle size={15} weight="fill" aria-hidden="true" />
                          Approve
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => {
                            setEditingId(proposal.id);
                            setDraft(buildInitialDraft(proposal));
                          }}
                          className="inline-flex items-center gap-1.5 rounded-full border border-terracotta-border bg-terracotta-soft px-4 py-2 text-xs font-bold text-terracotta hover:opacity-90 disabled:opacity-50"
                        >
                          <PencilSimple size={15} weight="fill" aria-hidden="true" />
                          Edit & Approve
                        </button>
                      </>
                    )}

                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleReject(proposal)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-border-strong bg-surface px-4 py-2 text-xs font-semibold text-ink-muted hover:border-terracotta hover:text-terracotta disabled:opacity-50"
                    >
                      <XCircle size={15} weight="fill" aria-hidden="true" />
                      Reject
                    </button>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
