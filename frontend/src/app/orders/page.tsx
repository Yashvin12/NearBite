"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  ArrowCounterClockwise,
  Bell,
  CalendarBlank,
  Check,
  Flag,
  QrCode,
  Receipt,
  SignIn,
  WarningCircle,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import {
  cancelOrder,
  cancelSubscription,
  fetchComplaints,
  fetchNotifications,
  fetchOrders,
  fetchSubscriptions,
  fetchVerifiedVisits,
  isPreviewMode,
  markAllNotificationsRead,
  markNotificationRead,
  repeatOrder,
} from "@/lib/api";
import { formatCurrency } from "@/lib/pricing";
import type {
  ComplaintRecord,
  NotificationsPayload,
  OrderRecord,
  SubscriptionRecord,
  VerifiedVisitRecord,
} from "@/types/engagement";

type ActivityTab = "orders" | "subscriptions" | "visits" | "notifications" | "complaints";

function statusPillClass(status: string): string {
  switch (status) {
    case "completed":
    case "active":
    case "resolved":
      return "bg-veg-soft text-veg";
    case "cancelled":
    case "dismissed":
      return "bg-surface-warm text-ink-muted";
    case "investigating":
    case "preparing":
      return "bg-terracotta-soft text-terracotta";
    default:
      return "bg-terracotta-soft text-ink-display";
  }
}

function OrdersHubContent() {
  const { user, token, isLoading: authLoading } = useAuth();
  const searchParams = useSearchParams();
  const initialTab = (searchParams.get("tab") as ActivityTab | null) ?? "orders";
  const [tab, setTab] = useState<ActivityTab>(initialTab);

  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [subscriptions, setSubscriptions] = useState<SubscriptionRecord[]>([]);
  const [visits, setVisits] = useState<VerifiedVisitRecord[]>([]);
  const [notifications, setNotifications] = useState<NotificationsPayload>({
    unread_count: 0,
    items: [],
  });
  const [complaints, setComplaints] = useState<ComplaintRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<string | null>(null);

  const preview = isPreviewMode();

  const loadAll = useCallback(async () => {
    if (preview || !token || !user || user.role !== "customer") {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [ord, sub, vis, notif, comp] = await Promise.all([
        fetchOrders(token),
        fetchSubscriptions(token),
        fetchVerifiedVisits(token),
        fetchNotifications(token),
        fetchComplaints(token),
      ]);
      setOrders(ord);
      setSubscriptions(sub);
      setVisits(vis);
      setNotifications(notif);
      setComplaints(comp);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not load your activity.");
    } finally {
      setLoading(false);
    }
  }, [preview, token, user]);

  useEffect(() => {
    if (!authLoading) {
      void loadAll();
    }
  }, [authLoading, loadAll]);

  async function handleRepeat(orderId: number) {
    if (!token) return;
    setActionBanner(null);
    setError(null);
    try {
      const next = await repeatOrder(token, orderId);
      setActionBanner(
        `Order #${next.id} placed at ${next.mess_name} for ${formatCurrency(next.final_price)}.`,
      );
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not repeat order.");
    }
  }

  async function handleCancelOrder(orderId: number) {
    if (!token) return;
    setError(null);
    try {
      await cancelOrder(token, orderId);
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not cancel order.");
    }
  }

  async function handleCancelSub(subId: number) {
    if (!token) return;
    setError(null);
    try {
      await cancelSubscription(token, subId);
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not cancel subscription.");
    }
  }

  async function handleReadOne(id: number) {
    if (!token) return;
    setError(null);
    try {
      await markNotificationRead(token, id);
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not mark notification read.");
    }
  }

  async function handleReadAll() {
    if (!token) return;
    setError(null);
    try {
      await markAllNotificationsRead(token);
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not mark notifications read.");
    }
  }

  const tabs: { key: ActivityTab; label: string; icon: typeof Receipt; count?: number }[] = [
    { key: "orders", label: "Orders", icon: Receipt, count: orders.length },
    {
      key: "subscriptions",
      label: "Subscriptions",
      icon: CalendarBlank,
      count: subscriptions.length,
    },
    { key: "visits", label: "QR Visits", icon: QrCode, count: visits.length },
    {
      key: "notifications",
      label: "Notifications",
      icon: Bell,
      count: notifications.unread_count,
    },
    { key: "complaints", label: "Complaints", icon: Flag, count: complaints.length },
  ];

  return (
    <div className="min-h-[100dvh] bg-canvas">
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-2 sm:px-6 lg:px-8">
          <Link href="/">
            <BrandLogo />
          </Link>
          <DesktopNav />
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 pb-10 pt-5 sm:px-6 lg:px-8">
        <h1 className="text-[24px] font-extrabold tracking-tight text-ink sm:text-[28px]">
          Orders &amp; Activity
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Track validated Orders, Subscriptions, QR Verified Visits, Notifications, and Complaints.
        </p>

        {preview || !user || user.role !== "customer" ? (
          <div className="mt-8 rounded-3xl border border-dashed border-border-strong bg-surface p-10 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-terracotta-soft text-terracotta">
              <SignIn size={24} weight="duotone" aria-hidden="true" />
            </div>
            <p className="mt-3 text-base font-bold text-ink">
              {preview ? "Connect Backend to View Activity" : "Customer Sign-In Required"}
            </p>
            <p className="mt-1 text-sm text-ink-muted">
              {preview
                ? "Set NEXT_PUBLIC_API_URL to load live Orders, Subscriptions, and Notifications."
                : "Sign in with a Customer account to manage Orders, Plans, and Verified Visits."}
            </p>
            {!preview && (
              <Link
                href="/auth"
                className="mt-5 inline-flex rounded-full bg-terracotta px-5 py-2.5 text-sm font-bold text-white shadow-cta hover:bg-terracotta-dark"
              >
                Sign in / Register
              </Link>
            )}
          </div>
        ) : (
          <>
            <div
              role="tablist"
              aria-label="Customer activity sections"
              className="no-scrollbar mt-5 flex gap-2 overflow-x-auto pb-1"
            >
              {tabs.map(({ key, label, icon: Icon, count }) => {
                const active = tab === key;
                return (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setTab(key)}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-bold transition-colors ${
                      active
                        ? "border-terracotta bg-terracotta text-white shadow-cta"
                        : "border-border bg-surface text-ink-muted hover:text-ink"
                    }`}
                  >
                    <Icon size={15} weight={active ? "fill" : "regular"} aria-hidden="true" />
                    <span>{label}</span>
                    {count !== undefined && count > 0 && (
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-[10px] tabular-nums ${
                          active ? "bg-white/25 text-white" : "bg-surface-warm text-ink"
                        }`}
                      >
                        {count}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>

            {actionBanner && (
              <div className="mt-4 rounded-2xl border border-veg/20 bg-veg-soft px-4 py-3 text-xs font-semibold text-veg">
                {actionBanner}
              </div>
            )}
            {error && (
              <div className="mt-4 flex items-center gap-2 rounded-2xl border border-terracotta-border bg-terracotta-soft px-4 py-3 text-xs font-medium text-ink-display">
                <WarningCircle size={16} className="shrink-0 text-terracotta" aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            {loading ? (
              <div className="mt-5 space-y-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-24 animate-pulse rounded-2xl bg-surface-warm" />
                ))}
              </div>
            ) : tab === "orders" ? (
              orders.length === 0 ? (
                <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
                  No orders yet.{" "}
                  <Link href="/search" className="font-semibold text-terracotta underline">
                    Discover nearby messes
                  </Link>
                </div>
              ) : (
                <div className="mt-5 space-y-3">
                  {orders.map((ord) => (
                    <div
                      key={ord.id}
                      className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <Link
                            href={`/messes/${ord.mess_slug}`}
                            className="text-base font-bold text-ink hover:text-terracotta"
                          >
                            {ord.mess_name}
                          </Link>
                          <p className="text-xs text-ink-muted">{ord.thali_name}</p>
                        </div>
                        <span
                          className={`rounded-full px-2.5 py-1 text-[11px] font-bold capitalize ${statusPillClass(
                            ord.status,
                          )}`}
                        >
                          {ord.status}
                        </span>
                      </div>
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3">
                        <div className="text-xs tabular-nums">
                          <span className="text-base font-extrabold text-ink">
                            {formatCurrency(ord.final_price)}
                          </span>
                          {ord.discount_amount > 0 && (
                            <span className="ml-2 text-ink-subtle line-through">
                              {formatCurrency(ord.original_price)}
                            </span>
                          )}
                          {ord.coupon_code && (
                            <span className="ml-2 rounded-md bg-terracotta-soft px-1.5 py-0.5 font-mono text-[10px] font-bold text-terracotta">
                              {ord.coupon_code}
                            </span>
                          )}
                        </div>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => handleRepeat(ord.id)}
                            className="inline-flex items-center gap-1 rounded-full bg-terracotta-soft px-3 py-1.5 text-xs font-bold text-terracotta hover:bg-terracotta hover:text-white"
                          >
                            <ArrowCounterClockwise size={13} weight="bold" aria-hidden="true" />
                            Repeat Order
                          </button>
                          {(ord.status === "confirmed" || ord.status === "preparing") && (
                            <button
                              type="button"
                              onClick={() => handleCancelOrder(ord.id)}
                              className="rounded-full border border-border px-3 py-1.5 text-xs font-semibold text-ink-muted hover:bg-surface-warm hover:text-ink"
                            >
                              Cancel
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : tab === "subscriptions" ? (
              subscriptions.length === 0 ? (
                <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
                  No weekly or monthly subscriptions yet.
                </div>
              ) : (
                <div className="mt-5 space-y-3">
                  {subscriptions.map((sub) => (
                    <div
                      key={sub.id}
                      className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <Link
                            href={`/messes/${sub.mess_slug}`}
                            className="text-base font-bold text-ink hover:text-terracotta"
                          >
                            {sub.mess_name}
                          </Link>
                          <p className="text-xs text-ink-muted capitalize">
                            {sub.plan_type} Plan · {sub.thali_name}
                          </p>
                        </div>
                        <span
                          className={`rounded-full px-2.5 py-1 text-[11px] font-bold capitalize ${statusPillClass(
                            sub.status,
                          )}`}
                        >
                          {sub.status}
                        </span>
                      </div>
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs tabular-nums">
                        <span className="text-ink-muted">
                          {sub.start_date} to {sub.end_date} ·{" "}
                          <strong className="text-ink">
                            {formatCurrency(sub.price_per_cycle)}
                          </strong>
                        </span>
                        {sub.status === "active" && (
                          <button
                            type="button"
                            onClick={() => handleCancelSub(sub.id)}
                            className="rounded-full border border-border px-3 py-1.5 font-semibold text-ink-muted hover:bg-surface-warm hover:text-ink"
                          >
                            Cancel Plan
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : tab === "visits" ? (
              visits.length === 0 ? (
                <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
                  No QR Verified Visits recorded yet. Open any mess page to check in.
                </div>
              ) : (
                <div className="mt-5 space-y-3">
                  {visits.map((visit) => (
                    <div
                      key={visit.id}
                      className="flex items-center justify-between gap-3 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
                    >
                      <div>
                        <Link
                          href={`/messes/${visit.mess_slug}`}
                          className="text-sm font-bold text-ink hover:text-terracotta"
                        >
                          {visit.mess_name}
                        </Link>
                        <p className="text-xs text-ink-muted tabular-nums">
                          Verified {new Date(visit.verified_at).toLocaleString()}
                        </p>
                      </div>
                      <span className="rounded-full bg-veg-soft px-2.5 py-1 text-[11px] font-bold text-veg">
                        QR Verified
                      </span>
                    </div>
                  ))}
                </div>
              )
            ) : tab === "notifications" ? (
              <div className="mt-5">
                {notifications.unread_count > 0 && (
                  <div className="mb-3 flex justify-end">
                    <button
                      type="button"
                      onClick={handleReadAll}
                      className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-3.5 py-1.5 text-xs font-semibold text-ink hover:bg-surface-warm"
                    >
                      <Check size={14} weight="bold" aria-hidden="true" />
                      Mark all read
                    </button>
                  </div>
                )}
                {notifications.items.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
                    No notifications yet.
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {notifications.items.map((n) => (
                      <div
                        key={n.id}
                        className={`flex items-start justify-between gap-3 rounded-2xl border p-4 shadow-warm-sm ${
                          n.is_read
                            ? "border-border bg-surface"
                            : "border-terracotta-border bg-terracotta-soft/50"
                        }`}
                      >
                        <div>
                          <p className="text-sm font-bold text-ink">{n.title}</p>
                          <p className="mt-0.5 text-xs text-ink-muted">{n.body}</p>
                        </div>
                        {!n.is_read && (
                          <button
                            type="button"
                            onClick={() => handleReadOne(n.id)}
                            className="shrink-0 rounded-full border border-terracotta-border bg-surface px-3 py-1 text-[11px] font-bold text-terracotta hover:bg-terracotta hover:text-white"
                          >
                            Mark read
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : complaints.length === 0 ? (
              <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
                No complaints lodged.
              </div>
            ) : (
              <div className="mt-5 space-y-3">
                {complaints.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <Link
                          href={`/messes/${c.mess_slug}`}
                          className="text-sm font-bold text-ink hover:text-terracotta"
                        >
                          {c.mess_name}
                        </Link>
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                          {c.category}
                        </p>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-1 text-[11px] font-bold capitalize ${statusPillClass(
                          c.status,
                        )}`}
                      >
                        {c.status}
                      </span>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-ink-muted">{c.description}</p>
                    {c.admin_notes && (
                      <p className="mt-2 rounded-xl bg-canvas p-2.5 text-xs text-ink">
                        <strong>Admin note:</strong> {c.admin_notes}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

export default function OrdersPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-5xl px-4 pt-10">
          <div className="h-32 animate-pulse rounded-2xl bg-surface-warm" />
        </div>
      }
    >
      <OrdersHubContent />
    </Suspense>
  );
}
