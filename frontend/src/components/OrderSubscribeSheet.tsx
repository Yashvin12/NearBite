"use client";

import Link from "next/link";
import { useState } from "react";
import {
  CalendarBlank,
  CheckCircle,
  Receipt,
  SignIn,
  Tag,
  WarningCircle,
  X,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { createSubscription, isPreviewMode, placeOrder } from "@/lib/api";
import { formatCurrency } from "@/lib/pricing";
import type { OrderRecord, SubscriptionPlan, SubscriptionRecord } from "@/types/engagement";
import type { RankedMess } from "@/types/nearbite";

interface OrderSubscribeSheetProps {
  mess: RankedMess;
  open: boolean;
  onClose: () => void;
  initialTab?: "order" | "subscribe";
}

export function OrderSubscribeSheet({
  mess,
  open,
  onClose,
  initialTab = "order",
}: OrderSubscribeSheetProps) {
  const { user, token } = useAuth();
  const [tab, setTab] = useState<"order" | "subscribe">(initialTab);
  const [couponCode, setCouponCode] = useState(mess.pricing.appliedCoupon?.code ?? "");
  const [planType, setPlanType] = useState<SubscriptionPlan>("weekly");
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmedOrder, setConfirmedOrder] = useState<OrderRecord | null>(null);
  const [confirmedSub, setConfirmedSub] = useState<SubscriptionRecord | null>(null);

  if (!open) return null;

  const preview = isPreviewMode();
  const isCustomer = Boolean(user && token && user.role === "customer");
  // Preview mirrors authoritative backend rule: Original Price × cycle days (server confirms).
  const weeklyEst = mess.originalPrice * 7;
  const monthlyEst = mess.originalPrice * 30;

  async function handleOrderSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSubmitting(true);
    setError(null);
    try {
      const order = await placeOrder(token, {
        mess_id: mess.id,
        coupon_code: couponCode.trim() || undefined,
      });
      setConfirmedOrder(order);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not place order.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubscribeSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSubmitting(true);
    setError(null);
    try {
      const sub = await createSubscription(token, {
        mess_id: mess.id,
        plan_type: planType,
        start_date: startDate,
      });
      setConfirmedSub(sub);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not activate subscription.");
    } finally {
      setSubmitting(false);
    }
  }

  function resetAndClose() {
    setError(null);
    setConfirmedOrder(null);
    setConfirmedSub(null);
    onClose();
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Order or subscribe at ${mess.name}`}
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
    >
      <div className="flex max-h-[90dvh] w-full max-w-md flex-col overflow-hidden rounded-t-2xl border border-border bg-surface shadow-warm-md sm:rounded-2xl">
        <div className="flex shrink-0 items-start justify-between gap-3 border-b border-border px-5 py-3.5">
          <div className="min-w-0">
            <h2 className="truncate text-[17px] font-extrabold text-ink">{mess.name}</h2>
            <p className="truncate text-xs text-ink-muted">{mess.signatureThaliName}</p>
          </div>
          <button
            type="button"
            onClick={resetAndClose}
            aria-label="Close modal"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-surface-muted text-ink hover:bg-border"
          >
            <X size={18} weight="bold" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-4">
          {confirmedOrder ? (
            <div className="text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-veg-soft text-veg">
                <CheckCircle size={28} weight="fill" aria-hidden="true" />
              </div>
              <h3 className="mt-3 text-lg font-extrabold text-ink">Order Confirmed</h3>
              <p className="mt-1 text-xs text-ink-muted">
                Server-validated receipt #{confirmedOrder.id}
              </p>
              <dl className="mt-4 divide-y divide-border rounded-xl border border-border bg-surface-subtle px-4 text-sm tabular-nums">
                <div className="flex justify-between py-2.5">
                  <dt className="text-ink-muted">Original Price</dt>
                  <dd className="font-semibold text-ink">
                    {formatCurrency(confirmedOrder.original_price)}
                  </dd>
                </div>
                {confirmedOrder.discount_amount > 0 && (
                  <div className="flex justify-between py-2.5 text-brand">
                    <dt className="flex items-center gap-1.5 font-medium">
                      <Tag size={14} weight="fill" aria-hidden="true" />
                      <span className="font-mono font-bold">{confirmedOrder.coupon_code}</span>
                    </dt>
                    <dd className="font-bold">
                      −{formatCurrency(confirmedOrder.discount_amount)}
                    </dd>
                  </div>
                )}
                <div className="flex justify-between py-2.5 text-base font-extrabold text-ink">
                  <dt>Effective Price</dt>
                  <dd>{formatCurrency(confirmedOrder.final_price)}</dd>
                </div>
              </dl>
              <div className="mt-5 flex gap-2.5">
                <Link
                  href="/orders"
                  onClick={resetAndClose}
                  className="flex min-h-[44px] flex-1 items-center justify-center rounded-xl bg-brand text-sm font-bold text-white hover:bg-brand-dark"
                >
                  View Orders
                </Link>
                <button
                  type="button"
                  onClick={resetAndClose}
                  className="min-h-[44px] flex-1 rounded-xl border border-border text-sm font-bold text-ink hover:bg-surface-muted"
                >
                  Done
                </button>
              </div>
            </div>
          ) : confirmedSub ? (
            <div className="text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-veg-soft text-veg">
                <CalendarBlank size={28} weight="fill" aria-hidden="true" />
              </div>
              <h3 className="mt-3 text-lg font-extrabold text-ink">Subscription Active</h3>
              <p className="mt-1 text-sm text-ink-muted">
                {confirmedSub.plan_type === "weekly" ? "Weekly" : "Monthly"} plan from{" "}
                <span className="font-semibold text-ink tabular-nums">
                  {confirmedSub.start_date}
                </span>{" "}
                to{" "}
                <span className="font-semibold text-ink tabular-nums">
                  {confirmedSub.end_date}
                </span>
                .
              </p>
              <p className="mt-2 text-xl font-extrabold text-ink tabular-nums">
                {formatCurrency(confirmedSub.price_per_cycle)}
                <span className="text-xs font-medium text-ink-muted"> / cycle</span>
              </p>
              <div className="mt-5 flex gap-2.5">
                <Link
                  href="/orders?tab=subscriptions"
                  onClick={resetAndClose}
                  className="flex min-h-[44px] flex-1 items-center justify-center rounded-xl bg-brand text-sm font-bold text-white hover:bg-brand-dark"
                >
                  Manage Plans
                </Link>
                <button
                  type="button"
                  onClick={resetAndClose}
                  className="min-h-[44px] flex-1 rounded-xl border border-border text-sm font-bold text-ink hover:bg-surface-muted"
                >
                  Done
                </button>
              </div>
            </div>
          ) : preview || !isCustomer ? (
            <div className="rounded-2xl border border-border bg-surface-subtle p-5 text-center">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-brand-soft text-brand">
                <SignIn size={22} weight="bold" aria-hidden="true" />
              </div>
              <h3 className="mt-3 text-sm font-extrabold text-ink">
                {preview
                  ? "Connect Backend to Place Orders"
                  : "Sign in as a Customer to Continue"}
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">
                {preview
                  ? "Set NEXT_PUBLIC_API_URL to enable server-validated Orders, Coupon redemption, and Subscriptions."
                  : "Every Order and Subscription is validated on the server using your Customer account."}
              </p>
              {!preview && (
                <Link
                  href="/auth"
                  onClick={resetAndClose}
                  className="mt-4 inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-xl bg-brand text-sm font-bold text-white hover:bg-brand-dark"
                >
                  <SignIn size={16} weight="bold" aria-hidden="true" />
                  Sign in / Register
                </Link>
              )}
            </div>
          ) : (
            <>
              <div
                role="tablist"
                aria-label="Order or subscription"
                className="grid grid-cols-2 gap-1 rounded-xl bg-surface-muted p-1"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "order"}
                  onClick={() => {
                    setTab("order");
                    setError(null);
                  }}
                  className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg text-xs font-bold transition-colors ${
                    tab === "order"
                      ? "bg-surface text-brand shadow-warm-sm"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  <Receipt size={15} weight="bold" aria-hidden="true" />
                  Order Thali
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "subscribe"}
                  onClick={() => {
                    setTab("subscribe");
                    setError(null);
                  }}
                  className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg text-xs font-bold transition-colors ${
                    tab === "subscribe"
                      ? "bg-surface text-brand shadow-warm-sm"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  <CalendarBlank size={15} weight="bold" aria-hidden="true" />
                  Subscribe
                </button>
              </div>

              {error && (
                <div className="mt-3 flex items-start gap-2 rounded-xl border border-brand-border bg-brand-soft px-3 py-2 text-xs font-medium text-ink">
                  <WarningCircle size={16} className="mt-0.5 shrink-0 text-brand" aria-hidden="true" />
                  <span>{error}</span>
                </div>
              )}

              {tab === "order" ? (
                <form onSubmit={handleOrderSubmit} className="mt-4 space-y-4">
                  <div className="rounded-xl border border-border bg-surface-subtle p-3.5 text-sm tabular-nums">
                    <div className="flex justify-between text-ink-muted">
                      <span>Original Price</span>
                      <span>{formatCurrency(mess.pricing.originalPrice)}</span>
                    </div>
                    <div className="mt-1 flex justify-between font-extrabold text-ink">
                      <span>Estimated Effective Price</span>
                      <span>{formatCurrency(mess.pricing.finalPrice)}</span>
                    </div>
                    <p className="mt-1.5 text-[11px] text-ink-muted">
                      Final price and Coupon eligibility are always verified on the server.
                    </p>
                  </div>

                  <div>
                    <label
                      htmlFor="order-coupon-code"
                      className="block text-xs font-bold text-ink"
                    >
                      Coupon Code (optional)
                    </label>
                    <input
                      id="order-coupon-code"
                      type="text"
                      value={couponCode}
                      onChange={(e) => setCouponCode(e.target.value.toUpperCase())}
                      placeholder="Leave blank to auto-apply best Coupon"
                      className="mt-1.5 min-h-[44px] w-full rounded-xl border border-border bg-surface px-3.5 font-mono text-sm uppercase text-ink placeholder:font-sans placeholder:normal-case placeholder:text-ink-subtle focus:border-brand focus:outline-none"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={submitting}
                    className="min-h-[48px] w-full rounded-xl bg-brand text-sm font-bold text-white transition-colors hover:bg-brand-dark disabled:opacity-60"
                  >
                    {submitting ? "Validating & Placing Order..." : "Confirm Order"}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleSubscribeSubmit} className="mt-4 space-y-4">
                  <div className="grid grid-cols-2 gap-2.5">
                    {(
                      [
                        { key: "weekly", label: "Weekly", days: "7 days", price: weeklyEst },
                        { key: "monthly", label: "Monthly", days: "30 days", price: monthlyEst },
                      ] as const
                    ).map((option) => {
                      const active = planType === option.key;
                      return (
                        <button
                          key={option.key}
                          type="button"
                          onClick={() => setPlanType(option.key)}
                          className={`rounded-xl border p-3.5 text-left transition-colors ${
                            active
                              ? "border-brand bg-brand-soft"
                              : "border-border bg-surface-subtle hover:border-border-strong"
                          }`}
                        >
                          <p className="text-sm font-extrabold text-ink">{option.label}</p>
                          <p className="text-[11px] text-ink-muted">{option.days}</p>
                          <p className="mt-2 text-base font-extrabold text-brand tabular-nums">
                            {formatCurrency(option.price)}
                          </p>
                        </button>
                      );
                    })}
                  </div>

                  <div>
                    <label
                      htmlFor="subscription-start-date"
                      className="block text-xs font-bold text-ink"
                    >
                      Start Date
                    </label>
                    <input
                      id="subscription-start-date"
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                      required
                      className="mt-1.5 min-h-[44px] w-full rounded-xl border border-border bg-surface px-3.5 text-sm text-ink tabular-nums focus:border-brand focus:outline-none"
                    />
                    <p className="mt-1.5 text-[11px] text-ink-muted">
                      Billed at Original Price × cycle days; final amount confirmed by the server.
                    </p>
                  </div>

                  <button
                    type="submit"
                    disabled={submitting}
                    className="min-h-[48px] w-full rounded-xl bg-brand text-sm font-bold text-white transition-colors hover:bg-brand-dark disabled:opacity-60"
                  >
                    {submitting
                      ? "Activating Plan..."
                      : `Start ${planType === "weekly" ? "Weekly" : "Monthly"} Subscription`}
                  </button>
                </form>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
