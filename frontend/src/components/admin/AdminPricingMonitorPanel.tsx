"use client";

import { ArrowDown, ArrowUp, Tag } from "@phosphor-icons/react";
import type { AdminPricingMonitor } from "@/types/admin";

function flagStyle(flag: string): string {
  switch (flag) {
    case "active":
      return "bg-veg-soft text-veg";
    case "high_discount":
    case "exhausted":
      return "bg-terracotta-soft text-terracotta";
    case "near_limit":
      return "bg-amber-soft text-amber";
    default:
      return "bg-surface-warm text-ink-muted";
  }
}

export function AdminPricingMonitorPanel({
  monitor,
}: {
  monitor: AdminPricingMonitor | null;
}) {
  if (!monitor) {
    return <div className="h-64 animate-pulse rounded-2xl border border-border bg-surface" />;
  }

  return (
    <div className="space-y-6">
      {/* Thali Effective Pricing */}
      <section className="space-y-2.5">
        <h2 className="text-sm font-bold text-ink-display">
          Thali Pricing & Effective Price Monitor ({monitor.thalis.length})
        </h2>
        <div className="overflow-x-auto rounded-2xl border border-border bg-surface shadow-warm-sm">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="border-b border-border bg-surface-warm/60 text-[11px] font-bold uppercase tracking-wide text-ink-muted">
              <tr>
                <th className="px-4 py-2.5">Mess / Thali</th>
                <th className="px-3 py-2.5">Diet</th>
                <th className="px-3 py-2.5 text-right">Items</th>
                <th className="px-3 py-2.5 text-right">Original</th>
                <th className="px-3 py-2.5 text-right">Effective</th>
                <th className="px-3 py-2.5">Coupon</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {monitor.thalis.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-6 text-center text-ink-muted">
                    No thalis found in this Region.
                  </td>
                </tr>
              ) : (
                monitor.thalis.map((t) => (
                  <tr key={t.thali_id} className="hover:bg-canvas/70">
                    <td className="px-4 py-2.5">
                      <p className="font-bold text-ink">{t.thali_name}</p>
                      <p className="text-[11px] text-ink-muted">
                        {t.mess_name} · {t.locality}
                      </p>
                    </td>
                    <td className="px-3 py-2.5 uppercase font-semibold text-ink-muted">
                      {t.dietary_preference}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{t.verified_item_count}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-ink-muted">
                      ₹{Math.round(t.original_price)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-extrabold tabular-nums text-ink-display">
                      ₹{Math.round(t.effective_price)}
                    </td>
                    <td className="px-3 py-2.5">
                      {t.applied_coupon_code ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-terracotta-soft px-2 py-0.5 font-mono text-[10px] font-bold tabular-nums text-terracotta">
                          <Tag size={10} weight="fill" aria-hidden="true" />
                          {t.applied_coupon_code} (-₹{Math.round(t.discount_amount)})
                        </span>
                      ) : (
                        <span className="text-ink-subtle">None</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          t.is_affordable
                            ? "bg-veg-soft text-veg"
                            : "bg-surface-warm text-ink-muted"
                        }`}
                      >
                        {t.is_affordable ? "Affordable" : "Standard"}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Coupons Monitor */}
      <section className="space-y-2.5">
        <h2 className="text-sm font-bold text-ink-display">
          Coupon Rules & Eligibility Monitor ({monitor.coupons.length})
        </h2>
        <div className="overflow-x-auto rounded-2xl border border-border bg-surface shadow-warm-sm">
          <table className="w-full min-w-[700px] text-left text-xs">
            <thead className="border-b border-border bg-surface-warm/60 text-[11px] font-bold uppercase tracking-wide text-ink-muted">
              <tr>
                <th className="px-4 py-2.5">Code / Mess</th>
                <th className="px-3 py-2.5">Discount</th>
                <th className="px-3 py-2.5 text-right">Min Order</th>
                <th className="px-3 py-2.5 text-right">Usage</th>
                <th className="px-3 py-2.5">Expires</th>
                <th className="px-4 py-2.5">Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {monitor.coupons.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-ink-muted">
                    No coupons registered in this Region.
                  </td>
                </tr>
              ) : (
                monitor.coupons.map((c) => (
                  <tr key={c.id} className="hover:bg-canvas/70">
                    <td className="px-4 py-2.5">
                      <p className="font-mono font-bold text-ink">{c.code}</p>
                      <p className="text-[11px] text-ink-muted">{c.mess_name}</p>
                    </td>
                    <td className="px-3 py-2.5 font-semibold tabular-nums">
                      {c.discount_type === "percent"
                        ? `${c.discount_value}%${c.max_discount_cap ? ` (cap ₹${c.max_discount_cap})` : ""}`
                        : `₹${c.discount_value} flat`}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">₹{c.min_order_value}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {c.usage_count} / {c.usage_limit} ({c.utilization_pct}%)
                    </td>
                    <td className="px-3 py-2.5 tabular-nums text-ink-muted">
                      {new Date(c.expires_at).toLocaleDateString("en-IN")}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${flagStyle(c.status_flag)}`}
                      >
                        {c.status_flag.replaceAll("_", " ")}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Recent Price Changes */}
      <section className="space-y-2.5">
        <h2 className="text-sm font-bold text-ink-display">
          Recent Price Changes from Audit Log
        </h2>
        {monitor.recent_price_changes.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-6 text-center text-xs text-ink-muted">
            No thali price changes logged inside this Region yet.
          </div>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {monitor.recent_price_changes.map((chg) => {
              const isSpike = chg.change_pct > 0;
              return (
                <div
                  key={chg.audit_log_id}
                  className="rounded-2xl border border-border bg-surface p-3.5 shadow-warm-sm"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-bold text-ink">{chg.thali_name}</p>
                      <p className="text-[11px] text-ink-muted">{chg.mess_name}</p>
                    </div>
                    <span
                      className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[10px] font-bold tabular-nums ${
                        Math.abs(chg.change_pct) >= 25
                          ? "bg-terracotta-soft text-terracotta"
                          : isSpike
                            ? "bg-amber-soft text-amber"
                            : "bg-veg-soft text-veg"
                      }`}
                    >
                      {isSpike ? (
                        <ArrowUp size={10} weight="bold" aria-hidden="true" />
                      ) : (
                        <ArrowDown size={10} weight="bold" aria-hidden="true" />
                      )}
                      {chg.change_pct > 0 ? `+${chg.change_pct}%` : `${chg.change_pct}%`}
                    </span>
                  </div>
                  <p className="mt-2 text-xs font-semibold tabular-nums text-ink-display">
                    ₹{Math.round(chg.old_price)} → ₹{Math.round(chg.new_price)}
                  </p>
                  <p className="mt-0.5 text-[10px] text-ink-subtle">
                    {new Date(chg.created_at).toLocaleString("en-IN")}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
