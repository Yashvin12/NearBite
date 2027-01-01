"use client";

import { useState } from "react";
import {
  CheckCircle,
  Plus,
  Trash,
  WarningCircle,
} from "@phosphor-icons/react";
import {
  completeOwnerOrder,
  createOwnerExpense,
  createOwnerInventoryItem,
  deleteOwnerExpense,
  deleteOwnerInventoryItem,
  respondOwnerComplaint,
  updateOwnerInventoryItem,
} from "@/lib/api";
import type {
  DailyExpenseListResult,
  InventoryListResult,
  OwnerComplaintRecord,
  OwnerComplaintStatus,
  OwnerOrderRecord,
  OwnerSubscriptionRecord,
} from "@/types/owner";

export function OwnerOperationsPanel({
  token,
  messId,
  inventory,
  expenses,
  subscriptions,
  orders,
  complaints,
  onChanged,
}: {
  token: string;
  messId: number;
  inventory: InventoryListResult | null;
  expenses: DailyExpenseListResult | null;
  subscriptions: OwnerSubscriptionRecord[];
  orders: OwnerOrderRecord[];
  complaints: OwnerComplaintRecord[];
  onChanged: (message: string) => Promise<void> | void;
}) {
  const [error, setError] = useState<string | null>(null);

  // Inventory form
  const [invName, setInvName] = useState("");
  const [invQty, setInvQty] = useState("");
  const [invUnit, setInvUnit] = useState("kg");
  const [invReorder, setInvReorder] = useState("5");

  // Expense form
  const [expCategory, setExpCategory] = useState("Vegetables");
  const [expAmount, setExpAmount] = useState("");
  const [expDate, setExpDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [expNote, setExpNote] = useState("");

  // Complaint responses
  const [responseDrafts, setResponseDrafts] = useState<Record<number, string>>({});
  const [statusDrafts, setStatusDrafts] = useState<Record<number, OwnerComplaintStatus>>({});

  async function runAction(fn: () => Promise<void>) {
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Operation failed");
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-terracotta-border bg-terracotta-soft px-3.5 py-2.5 text-xs font-semibold text-terracotta"
        >
          <WarningCircle size={16} weight="fill" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Inventory */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-ink-display">Inventory & Stock Alerts</h3>
          {inventory && inventory.low_stock_count > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-soft px-2.5 py-0.5 text-[11px] font-bold text-amber tabular-nums">
              <WarningCircle size={13} weight="fill" aria-hidden="true" />
              {inventory.low_stock_count} low stock
            </span>
          )}
        </div>

        <form
          className="mt-3 grid gap-2 sm:grid-cols-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (!invName.trim() || !invQty) return;
            void runAction(async () => {
              await createOwnerInventoryItem(token, messId, {
                name: invName.trim(),
                quantity: Number(invQty),
                unit: invUnit.trim() || "kg",
                reorder_threshold: Number(invReorder || 0),
              });
              setInvName("");
              setInvQty("");
              await onChanged("Inventory item added.");
            });
          }}
        >
          <input
            type="text"
            aria-label="Inventory item name"
            value={invName}
            onChange={(e) => setInvName(e.target.value)}
            placeholder="Ingredient (e.g. Atta)"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink sm:col-span-2"
          />
          <input
            type="number"
            aria-label="Inventory quantity"
            min={0}
            step="0.5"
            value={invQty}
            onChange={(e) => setInvQty(e.target.value)}
            placeholder="Qty"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink tabular-nums"
          />
          <select
            aria-label="Inventory unit"
            value={invUnit}
            onChange={(e) => setInvUnit(e.target.value)}
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          >
            <option value="kg">kg</option>
            <option value="g">g</option>
            <option value="L">L</option>
            <option value="pcs">pcs</option>
          </select>
          <input
            type="number"
            aria-label="Reorder threshold"
            min={0}
            step="0.5"
            value={invReorder}
            onChange={(e) => setInvReorder(e.target.value)}
            placeholder="Alert at"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink tabular-nums"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1 rounded-xl bg-terracotta px-3 py-2 text-xs font-bold text-white hover:bg-terracotta-dark"
          >
            <Plus size={14} weight="bold" aria-hidden="true" />
            Add Stock
          </button>
        </form>

        <div className="mt-3 divide-y divide-border">
          {(inventory?.items ?? []).map((item) => (
            <div
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-2 py-2.5"
            >
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-ink">{item.name}</span>
                {item.is_low_stock && (
                  <span className="rounded-full bg-amber-soft px-2 py-0.5 text-[10px] font-bold text-amber">
                    Low stock
                  </span>
                )}
                <span className="text-[11px] text-ink-muted tabular-nums">
                  {item.quantity} {item.unit} (alert ≤ {item.reorder_threshold})
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() =>
                    void runAction(async () => {
                      await updateOwnerInventoryItem(token, item.id, {
                        quantity: item.quantity + 5,
                      });
                      await onChanged(`Restocked ${item.name} (+5 ${item.unit}).`);
                    })
                  }
                  className="rounded-full border border-veg/30 bg-veg-soft px-2.5 py-1 text-[10px] font-bold text-veg"
                >
                  +5 {item.unit}
                </button>
                <button
                  type="button"
                  aria-label={`Delete ${item.name}`}
                  onClick={() =>
                    void runAction(async () => {
                      await deleteOwnerInventoryItem(token, item.id);
                      await onChanged(`${item.name} deleted.`);
                    })
                  }
                  className="rounded-full p-1 text-ink-subtle hover:text-terracotta"
                >
                  <Trash size={14} weight="bold" aria-hidden="true" />
                </button>
              </div>
            </div>
          ))}
          {inventory && inventory.items.length === 0 && (
            <p className="py-3 text-xs text-ink-muted">No inventory items tracked yet.</p>
          )}
        </div>
      </section>

      {/* Daily Expenses */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-ink-display">Daily Expenses (30d)</h3>
          <span className="font-mono text-xs font-bold text-ink-display tabular-nums">
            Total ₹{Math.round(expenses?.total_amount ?? 0).toLocaleString("en-IN")}
          </span>
        </div>

        <form
          className="mt-3 grid gap-2 sm:grid-cols-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (!expAmount || Number(expAmount) <= 0) return;
            void runAction(async () => {
              await createOwnerExpense(token, messId, {
                category: expCategory,
                amount: Number(expAmount),
                expense_date: expDate || undefined,
                note: expNote.trim() || undefined,
              });
              setExpAmount("");
              setExpNote("");
              await onChanged("Expense recorded.");
            });
          }}
        >
          <select
            aria-label="Expense category"
            value={expCategory}
            onChange={(e) => setExpCategory(e.target.value)}
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          >
            <option>Vegetables</option>
            <option>Groceries</option>
            <option>Dairy</option>
            <option>Gas / Fuel</option>
            <option>Staff</option>
            <option>Packaging</option>
          </select>
          <input
            type="number"
            aria-label="Expense amount"
            min={1}
            value={expAmount}
            onChange={(e) => setExpAmount(e.target.value)}
            placeholder="Amount ₹"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink tabular-nums"
          />
          <input
            type="date"
            aria-label="Expense date"
            value={expDate}
            onChange={(e) => setExpDate(e.target.value)}
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          />
          <input
            type="text"
            aria-label="Expense note"
            value={expNote}
            onChange={(e) => setExpNote(e.target.value)}
            placeholder="Note (optional)"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink sm:col-span-2"
          />
          <button
            type="submit"
            className="rounded-xl bg-terracotta px-3 py-2 text-xs font-bold text-white hover:bg-terracotta-dark"
          >
            Log Expense
          </button>
        </form>

        <div className="mt-3 divide-y divide-border">
          {(expenses?.items ?? []).slice(0, 10).map((exp) => (
            <div key={exp.id} className="flex items-center justify-between gap-2 py-2">
              <div>
                <p className="text-xs font-semibold text-ink">
                  {exp.category}{" "}
                  <span className="font-normal text-ink-muted">· {exp.expense_date}</span>
                </p>
                {exp.note && <p className="text-[11px] text-ink-muted">{exp.note}</p>}
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold text-ink tabular-nums">₹{exp.amount}</span>
                <button
                  type="button"
                  aria-label="Delete expense"
                  onClick={() =>
                    void runAction(async () => {
                      await deleteOwnerExpense(token, exp.id);
                      await onChanged("Expense deleted.");
                    })
                  }
                  className="text-ink-subtle hover:text-terracotta"
                >
                  <Trash size={14} weight="bold" aria-hidden="true" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Orders & Subscriptions */}
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <h3 className="text-sm font-bold text-ink-display">Recent Orders</h3>
          <div className="mt-3 divide-y divide-border">
            {orders.slice(0, 8).map((order) => (
              <div key={order.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="text-xs font-semibold text-ink">
                    {order.customer_name} · {order.thali_name}
                  </p>
                  <p className="text-[11px] text-ink-muted tabular-nums">
                    ₹{order.final_price} · {order.status}
                  </p>
                </div>
                {order.status !== "completed" && order.status !== "cancelled" && (
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(async () => {
                        await completeOwnerOrder(token, order.id);
                        await onChanged(`Order #${order.id} marked completed.`);
                      })
                    }
                    className="inline-flex items-center gap-1 rounded-full bg-veg-soft px-2.5 py-1 text-[10px] font-bold text-veg"
                  >
                    <CheckCircle size={12} weight="fill" aria-hidden="true" />
                    Complete
                  </button>
                )}
              </div>
            ))}
            {orders.length === 0 && (
              <p className="py-3 text-xs text-ink-muted">No orders yet.</p>
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <h3 className="text-sm font-bold text-ink-display">
            Subscriptions ({subscriptions.length})
          </h3>
          <div className="mt-3 divide-y divide-border">
            {subscriptions.map((sub) => (
              <div key={sub.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="text-xs font-semibold text-ink">
                    {sub.customer_name} · {sub.thali_name}
                  </p>
                  <p className="text-[11px] text-ink-muted">
                    {sub.plan_type} · {sub.start_date} → {sub.end_date}
                  </p>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                    sub.status === "active"
                      ? "bg-veg-soft text-veg"
                      : "bg-surface-warm text-ink-muted"
                  }`}
                >
                  {sub.status}
                </span>
              </div>
            ))}
            {subscriptions.length === 0 && (
              <p className="py-3 text-xs text-ink-muted">No subscriptions yet.</p>
            )}
          </div>
        </section>
      </div>

      {/* Complaints */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <h3 className="text-sm font-bold text-ink-display">Customer Complaints</h3>
        <div className="mt-3 space-y-3">
          {complaints.map((c) => {
            const draft = responseDrafts[c.id] ?? c.owner_response ?? "";
            return (
              <article key={c.id} className="rounded-xl border border-border bg-canvas p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-ink">{c.customer_name}</span>
                    <span className="rounded-full bg-surface-warm px-2 py-0.5 text-[10px] font-semibold uppercase text-ink-muted">
                      {c.category}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                        c.status === "resolved"
                          ? "bg-veg-soft text-veg"
                          : "bg-amber-soft text-amber"
                      }`}
                    >
                      {c.status}
                    </span>
                  </div>
                  <span className="text-[11px] text-ink-subtle tabular-nums">
                    {new Date(c.created_at).toLocaleDateString()}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-ink">{c.description}</p>
                <div className="mt-2.5 flex flex-col gap-2 sm:flex-row">
                  <input
                    type="text"
                    aria-label={`Response for complaint ${c.id}`}
                    value={draft}
                    onChange={(e) =>
                      setResponseDrafts((prev) => ({ ...prev, [c.id]: e.target.value }))
                    }
                    placeholder="Write your response to the customer..."
                    className="flex-1 rounded-lg border border-border-strong bg-surface px-3 py-1.5 text-xs text-ink"
                  />
                  <select
                    aria-label={`Status for complaint ${c.id}`}
                    value={statusDrafts[c.id] ?? "resolved"}
                    onChange={(e) =>
                      setStatusDrafts((prev) => ({
                        ...prev,
                        [c.id]: e.target.value as OwnerComplaintStatus,
                      }))
                    }
                    className="rounded-lg border border-border-strong bg-surface px-2.5 py-1.5 text-xs text-ink"
                  >
                    <option value="investigating">Investigating</option>
                    <option value="resolved">Resolved</option>
                    <option value="dismissed">Dismissed</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => {
                      if (!draft.trim()) return;
                      const chosenStatus = statusDrafts[c.id] ?? "resolved";
                      void runAction(async () => {
                        await respondOwnerComplaint(token, c.id, {
                          owner_response: draft.trim(),
                          status: chosenStatus,
                        });
                        await onChanged(
                          `Responded to complaint #${c.id} (${chosenStatus}) and notified customer.`,
                        );
                      });
                    }}
                    className="rounded-full bg-veg px-3.5 py-1.5 text-xs font-bold text-white hover:opacity-90"
                  >
                    Send Reply
                  </button>
                </div>
              </article>
            );
          })}
          {complaints.length === 0 && (
            <p className="py-3 text-xs text-ink-muted">No complaints recorded.</p>
          )}
        </div>
      </section>
    </div>
  );
}
