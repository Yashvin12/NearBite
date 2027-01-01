"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ChartBar,
  CheckCircle,
  ClockCounterClockwise,
  ListChecks,
  LockKey,
  Storefront,
  WarningCircle,
  Wrench,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { OwnerAIAssistantPanel } from "@/components/owner/OwnerAIAssistantPanel";
import { OwnerAnalyticsPanel } from "@/components/owner/OwnerAnalyticsPanel";
import { OwnerAuditLogPanel } from "@/components/owner/OwnerAuditLogPanel";
import { OwnerCatalogPanel } from "@/components/owner/OwnerCatalogPanel";
import { OwnerOperationsPanel } from "@/components/owner/OwnerOperationsPanel";
import { OwnerProposalsPanel } from "@/components/owner/OwnerProposalsPanel";
import {
  fetchOwnerAnalytics,
  fetchOwnerAuditLogs,
  fetchOwnerComplaints,
  fetchOwnerCoupons,
  fetchOwnerExpenses,
  fetchOwnerInventory,
  fetchOwnerMenuItems,
  fetchOwnerMesses,
  fetchOwnerOrders,
  fetchOwnerProposals,
  fetchOwnerSubscriptions,
  fetchOwnerThalis,
  isPreviewMode,
} from "@/lib/api";
import type {
  AuditLogRecord,
  DailyExpenseListResult,
  InventoryListResult,
  OwnerAnalytics,
  OwnerComplaintRecord,
  OwnerCoupon,
  OwnerMenuItem,
  OwnerMess,
  OwnerOrderRecord,
  OwnerSubscriptionRecord,
  OwnerThali,
  ProposalRecord,
} from "@/types/owner";

type OwnerTab = "proposals" | "analytics" | "catalog" | "operations" | "audit";

export function OwnerPortalClient() {
  const { user, token, isLoading } = useAuth();
  const preview = isPreviewMode();

  const [tab, setTab] = useState<OwnerTab>("proposals");
  const [messes, setMesses] = useState<OwnerMess[]>([]);
  const [selectedMessId, setSelectedMessId] = useState<number | null>(null);
  const [proposals, setProposals] = useState<ProposalRecord[]>([]);
  const [analytics, setAnalytics] = useState<OwnerAnalytics | null>(null);
  const [thalis, setThalis] = useState<OwnerThali[]>([]);
  const [menuItems, setMenuItems] = useState<OwnerMenuItem[]>([]);
  const [coupons, setCoupons] = useState<OwnerCoupon[]>([]);
  const [inventory, setInventory] = useState<InventoryListResult | null>(null);
  const [expenses, setExpenses] = useState<DailyExpenseListResult | null>(null);
  const [subscriptions, setSubscriptions] = useState<OwnerSubscriptionRecord[]>([]);
  const [orders, setOrders] = useState<OwnerOrderRecord[]>([]);
  const [complaints, setComplaints] = useState<OwnerComplaintRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [isBootstrapping, setIsBootstrapping] = useState(false);

  const loadMessWorkspace = useCallback(
    async (authToken: string, messId: number) => {
      const [
        propList,
        analyticsData,
        thaliList,
        menuList,
        couponList,
        invData,
        expData,
        subList,
        orderList,
        complaintList,
        logList,
      ] = await Promise.all([
        fetchOwnerProposals(authToken, { messId }),
        fetchOwnerAnalytics(authToken, messId),
        fetchOwnerThalis(authToken, messId),
        fetchOwnerMenuItems(authToken, messId),
        fetchOwnerCoupons(authToken, messId),
        fetchOwnerInventory(authToken, messId),
        fetchOwnerExpenses(authToken, messId, 30),
        fetchOwnerSubscriptions(authToken, messId),
        fetchOwnerOrders(authToken, messId),
        fetchOwnerComplaints(authToken, messId),
        fetchOwnerAuditLogs(authToken, messId),
      ]);
      setProposals(propList);
      setAnalytics(analyticsData);
      setThalis(thaliList);
      setMenuItems(menuList);
      setCoupons(couponList);
      setInventory(invData);
      setExpenses(expData);
      setSubscriptions(subList);
      setOrders(orderList);
      setComplaints(complaintList);
      setAuditLogs(logList);
    },
    [],
  );

  const refreshAll = useCallback(
    async (message?: string) => {
      if (!token || !user || user.role !== "owner") return;
      setError(null);
      setIsBootstrapping(true);
      try {
        const owned = await fetchOwnerMesses(token);
        setMesses(owned);
        const activeId =
          selectedMessId && owned.some((m) => m.id === selectedMessId)
            ? selectedMessId
            : owned[0]?.id ?? null;
        setSelectedMessId(activeId);
        if (activeId !== null) {
          await loadMessWorkspace(token, activeId);
        }
        if (message) {
          setToast(message);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load owner portal");
      } finally {
        setIsBootstrapping(false);
      }
    },
    [loadMessWorkspace, selectedMessId, token, user],
  );

  useEffect(() => {
    if (!preview && token && user && user.role === "owner") {
      void refreshAll();
    }
  }, [preview, refreshAll, token, user]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-44 animate-pulse rounded-2xl border border-border bg-surface" />
        <div className="h-64 animate-pulse rounded-2xl border border-border bg-surface" />
      </div>
    );
  }

  if (preview) {
    return (
      <div className="rounded-2xl border border-terracotta-border bg-terracotta-soft p-5 text-sm text-ink-display">
        <p className="font-bold">Connect backend to launch the Mess Owner AI Portal</p>
        <p className="mt-1 text-xs text-ink-muted">
          Set <code className="font-mono font-semibold">NEXT_PUBLIC_API_URL</code> and sign in
          with a <span className="font-semibold">Mess Owner</span> account to use voice/OCR/text AI
          commands, approval diffs, inventory alerts, and Recharts analytics.
        </p>
      </div>
    );
  }

  if (!user || user.role !== "owner" || !token) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-surface p-5 shadow-warm-sm">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-surface-warm text-terracotta">
            <LockKey size={20} weight="fill" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-bold text-ink">
              {user ? `Signed in as ${user.role}` : "Mess Owner authentication required"}
            </p>
            <p className="text-xs text-ink-muted">
              Sign in with a Mess Owner account to manage menus, AI proposals, and analytics.
            </p>
          </div>
        </div>
        <Link
          href="/auth"
          className="rounded-full bg-terracotta px-4 py-2 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark"
        >
          Go to sign in
        </Link>
      </div>
    );
  }

  const activeMess = messes.find((m) => m.id === selectedMessId) ?? null;
  const pendingCount = proposals.filter((p) => p.status === "pending").length;

  const tabs: { id: OwnerTab; label: string; icon: typeof ListChecks; badge?: number }[] = [
    { id: "proposals", label: "Approvals", icon: ListChecks, badge: pendingCount },
    { id: "analytics", label: "Analytics", icon: ChartBar },
    { id: "catalog", label: "Menu & Coupons", icon: Storefront },
    { id: "operations", label: "Ops & Stock", icon: Wrench, badge: inventory?.low_stock_count ?? 0 },
    { id: "audit", label: "Audit Log", icon: ClockCounterClockwise },
  ];

  return (
    <div className="space-y-5">
      {messes.length > 1 && (
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="owner-mess-select" className="text-xs font-bold text-ink-muted">
            Managing mess:
          </label>
          <select
            id="owner-mess-select"
            value={selectedMessId ?? ""}
            onChange={(e) => {
              const id = Number(e.target.value);
              setSelectedMessId(id);
              setError(null);
              void loadMessWorkspace(token, id).catch((err: unknown) => {
                setError(err instanceof Error ? err.message : "Failed to load selected mess");
              });
            }}
            className="rounded-full border border-border-strong bg-surface px-4 py-1.5 text-xs font-semibold text-ink"
          >
            {messes.map((mess) => (
              <option key={mess.id} value={mess.id}>
                {mess.name} ({mess.locality})
              </option>
            ))}
          </select>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-terracotta-border bg-terracotta-soft px-4 py-3 text-xs font-semibold text-terracotta"
        >
          <WarningCircle size={16} weight="fill" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {toast && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-veg/25 bg-veg-soft px-4 py-3 text-xs font-semibold text-veg"
        >
          <CheckCircle size={16} weight="fill" aria-hidden="true" />
          <span>{toast}</span>
        </div>
      )}

      {isBootstrapping && !activeMess ? (
        <div className="space-y-4">
          <div className="h-44 animate-pulse rounded-2xl border border-border bg-surface" />
          <div className="h-64 animate-pulse rounded-2xl border border-border bg-surface" />
        </div>
      ) : !activeMess ? (
        <div className="rounded-2xl border border-border bg-surface p-8 text-center text-sm text-ink-muted">
          No messes are currently assigned to your owner account.
        </div>
      ) : (
        <>
          <OwnerAIAssistantPanel
            token={token}
            messId={activeMess.id}
            messName={activeMess.name}
            onProposalCreated={(result) => {
              setTab("proposals");
              void refreshAll(
                result.proposal
                  ? `Change Proposal #${result.proposal.id} ready for review.`
                  : undefined,
              );
            }}
          />

          <nav
            aria-label="Mess Owner sections"
            className="no-scrollbar flex gap-2 overflow-x-auto pb-1"
          >
            {tabs.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold transition ${
                    active
                      ? "bg-terracotta text-white shadow-cta"
                      : "border border-border bg-surface text-ink-muted hover:text-ink"
                  }`}
                >
                  <Icon size={15} weight={active ? "fill" : "regular"} aria-hidden="true" />
                  {item.label}
                  {item.badge !== undefined && item.badge > 0 && (
                    <span
                      className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                        active ? "bg-white/25 text-white" : "bg-terracotta-soft text-terracotta"
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {tab === "proposals" && (
            <OwnerProposalsPanel
              token={token}
              proposals={proposals}
              onChanged={(msg) => refreshAll(msg)}
            />
          )}

          {tab === "analytics" && <OwnerAnalyticsPanel analytics={analytics} />}

          {tab === "catalog" && (
            <OwnerCatalogPanel
              token={token}
              mess={activeMess}
              thalis={thalis}
              menuItems={menuItems}
              coupons={coupons}
              onChanged={(msg) => refreshAll(msg)}
            />
          )}

          {tab === "operations" && (
            <OwnerOperationsPanel
              token={token}
              messId={activeMess.id}
              inventory={inventory}
              expenses={expenses}
              subscriptions={subscriptions}
              orders={orders}
              complaints={complaints}
              onChanged={(msg) => refreshAll(msg)}
            />
          )}

          {tab === "audit" && <OwnerAuditLogPanel logs={auditLogs} />}
        </>
      )}
    </div>
  );
}
