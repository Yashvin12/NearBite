"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ChartBar,
  CheckCircle,
  DownloadSimple,
  LockKey,
  MapTrifold,
  Megaphone,
  SealCheck,
  ShieldWarning,
  Tag,
  WarningCircle,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { AdminAnomaliesPanel } from "@/components/admin/AdminAnomaliesPanel";
import { AdminBroadcastPanel } from "@/components/admin/AdminBroadcastPanel";
import { AdminComplaintsPanel } from "@/components/admin/AdminComplaintsPanel";
import { AdminKPIsPanel } from "@/components/admin/AdminKPIsPanel";
import { AdminPricingMonitorPanel } from "@/components/admin/AdminPricingMonitorPanel";
import { AdminVerificationPanel } from "@/components/admin/AdminVerificationPanel";
import {
  broadcastAdminNotification,
  downloadAdminReport,
  fetchAdminAnomalies,
  fetchAdminComplaints,
  fetchAdminKPIs,
  fetchAdminMapData,
  fetchAdminMesses,
  fetchAdminPricingMonitor,
  isPreviewMode,
  updateAdminComplaint,
  updateAdminRegionRadius,
  verifyAdminMess,
} from "@/lib/api";
import type {
  AdminAnomaliesReport,
  AdminComplaintRecord,
  AdminComplaintStatus,
  AdminKPIs,
  AdminMapData,
  AdminMessRecord,
  AdminPricingMonitor,
} from "@/types/admin";

const AdminRegionMap = dynamic(
  () => import("@/components/admin/AdminRegionMap").then((mod) => mod.AdminRegionMap),
  {
    ssr: false,
    loading: () => (
      <div className="h-[460px] w-full animate-pulse rounded-3xl border border-border bg-surface-warm" />
    ),
  },
);

type AdminTab =
  | "kpis"
  | "map"
  | "verification"
  | "pricing"
  | "complaints"
  | "anomalies"
  | "broadcast";

export function AdminPortalClient() {
  const { user, token, isLoading } = useAuth();
  const preview = isPreviewMode();

  const [tab, setTab] = useState<AdminTab>("kpis");
  const [kpis, setKpis] = useState<AdminKPIs | null>(null);
  const [mapData, setMapData] = useState<AdminMapData | null>(null);
  const [messes, setMesses] = useState<AdminMessRecord[]>([]);
  const [monitor, setMonitor] = useState<AdminPricingMonitor | null>(null);
  const [complaints, setComplaints] = useState<AdminComplaintRecord[]>([]);
  const [anomalies, setAnomalies] = useState<AdminAnomaliesReport | null>(null);
  const [radiusInput, setRadiusInput] = useState("20");
  const [updatingRadius, setUpdatingRadius] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [bootstrapping, setBootstrapping] = useState(false);

  const refreshAll = useCallback(
    async (message?: string) => {
      if (!token || !user || user.role !== "admin") return;
      setError(null);
      try {
        const [kpiRes, mapRes, messRes, monitorRes, compRes, anomRes] =
          await Promise.all([
            fetchAdminKPIs(token),
            fetchAdminMapData(token),
            fetchAdminMesses(token),
            fetchAdminPricingMonitor(token),
            fetchAdminComplaints(token),
            fetchAdminAnomalies(token),
          ]);
        setKpis(kpiRes);
        setMapData(mapRes);
        setMesses(messRes);
        setMonitor(monitorRes);
        setComplaints(compRes);
        setAnomalies(anomRes);
        setRadiusInput(String(kpiRes.region.radius_km));
        if (message) {
          setToast(message);
          window.setTimeout(() => setToast(null), 3500);
        }
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load Regional Admin data",
        );
      }
    },
    [token, user],
  );

  useEffect(() => {
    if (preview || !token || !user || user.role !== "admin") return;
    setBootstrapping(true);
    void refreshAll().finally(() => setBootstrapping(false));
  }, [preview, refreshAll, token, user]);

  async function handleRadiusSave(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!token) return;
    const parsed = Number(radiusInput);
    if (!Number.isFinite(parsed) || parsed < 0.5 || parsed > 100) {
      setError("Radius must be between 0.5 km and 100 km.");
      return;
    }
    setUpdatingRadius(true);
    try {
      await updateAdminRegionRadius(token, parsed);
      await refreshAll(`Region radius updated to ${parsed} km.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update radius");
    } finally {
      setUpdatingRadius(false);
    }
  }

  async function handleVerify(
    messId: number,
    status: "approved" | "rejected",
    notes?: string,
  ) {
    if (!token) return;
    try {
      const res = await verifyAdminMess(token, messId, { status, notes });
      await refreshAll(`${res.name} marked as ${res.verification_status}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification update failed");
    }
  }

  async function handleComplaintUpdate(
    complaintId: number,
    status: AdminComplaintStatus,
    adminNotes?: string,
  ) {
    if (!token) return;
    try {
      await updateAdminComplaint(token, complaintId, {
        status,
        admin_notes: adminNotes,
      });
      await refreshAll(`Complaint #${complaintId} updated to ${status}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Complaint update failed");
    }
  }

  async function handleBroadcast(input: {
    title: string;
    body: string;
    verified_only: boolean;
    owner_ids?: number[];
  }) {
    if (!token) return;
    try {
      const res = await broadcastAdminNotification(token, input);
      await refreshAll(
        `Broadcast sent to ${res.recipients_count} Mess Owner(s).`,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Broadcast failed");
    }
  }

  async function handleExport(fmt: "json" | "csv") {
    if (!token) return;
    try {
      const { blob, filename } = await downloadAdminReport(token, fmt);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setToast(`Downloaded ${filename}`);
      window.setTimeout(() => setToast(null), 3500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report export failed");
    }
  }

  if (isLoading) {
    return <div className="h-44 animate-pulse rounded-3xl border border-border bg-surface" />;
  }

  if (preview) {
    return (
      <div className="rounded-2xl border border-terracotta-border bg-terracotta-soft p-5 text-sm text-ink-display">
        <p className="font-bold">Connect backend to open Regional Admin Portal</p>
        <p className="mt-1 text-xs text-ink-muted">
          Set <code className="font-mono font-semibold">NEXT_PUBLIC_API_URL</code> and sign in
          with a <span className="font-semibold">Regional Admin</span> account to view live
          radius KPIs, map layers, verification queues, complaints, and anomaly alerts.
        </p>
      </div>
    );
  }

  if (!user || user.role !== "admin") {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-surface p-6 shadow-warm-sm">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-surface-warm text-terracotta">
            <LockKey size={22} weight="fill" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-bold text-ink">
              {user ? `Signed in as ${user.role}` : "Regional Admin sign-in required"}
            </p>
            <p className="text-xs text-ink-muted">
              Sign in with a <span className="font-semibold">admin</span> account to manage your
              assigned Region.
            </p>
          </div>
        </div>
        <Link
          href="/auth"
          className="rounded-full bg-terracotta px-5 py-2.5 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark"
        >
          Go to sign in
        </Link>
      </div>
    );
  }

  const pendingVerifyCount = messes.filter((m) => m.verification_status === "pending").length;
  const openComplaintCount = complaints.filter(
    (c) => c.status === "open" || c.status === "investigating",
  ).length;
  const anomalyCount = anomalies?.summary.total ?? 0;

  const tabs: { id: AdminTab; label: string; icon: React.ReactNode; badge?: number }[] = [
    { id: "kpis", label: "KPIs", icon: <ChartBar size={15} weight="bold" aria-hidden="true" /> },
    { id: "map", label: "Regional Map", icon: <MapTrifold size={15} weight="bold" aria-hidden="true" /> },
    {
      id: "verification",
      label: "Verification",
      icon: <SealCheck size={15} weight="bold" aria-hidden="true" />,
      badge: pendingVerifyCount || undefined,
    },
    { id: "pricing", label: "Pricing & Coupons", icon: <Tag size={15} weight="bold" aria-hidden="true" /> },
    {
      id: "complaints",
      label: "Complaints",
      icon: <WarningCircle size={15} weight="bold" aria-hidden="true" />,
      badge: openComplaintCount || undefined,
    },
    {
      id: "anomalies",
      label: "Anomalies",
      icon: <ShieldWarning size={15} weight="bold" aria-hidden="true" />,
      badge: anomalyCount || undefined,
    },
    { id: "broadcast", label: "Broadcast & Export", icon: <Megaphone size={15} weight="bold" aria-hidden="true" /> },
  ];

  return (
    <div className="space-y-5 pb-20">
      {/* Region Header Bar */}
      <div className="flex flex-col gap-3 rounded-3xl border border-border bg-surface p-4 shadow-warm-sm lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wide text-terracotta">
            Assigned Region
          </p>
          <h1 className="text-xl font-bold tracking-tight text-ink-display sm:text-2xl">
            {kpis?.region.name ?? "Regional Admin Portal"}
          </h1>
          <p className="text-xs text-ink-muted tabular-nums">
            {kpis
              ? `Center (${kpis.region.center_lat.toFixed(4)}, ${kpis.region.center_lng.toFixed(4)}) · ${kpis.business.total_messes} messes inside ${kpis.region.radius_km} km`
              : "Loading region telemetry..."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <form onSubmit={(e) => void handleRadiusSave(e)} className="flex items-center gap-1.5">
            <label htmlFor="region-radius-input" className="text-xs font-semibold text-ink-muted">
              Radius (km)
            </label>
            <input
              id="region-radius-input"
              type="number"
              step="0.5"
              min="0.5"
              max="100"
              value={radiusInput}
              onChange={(e) => setRadiusInput(e.target.value)}
              className="w-20 rounded-full border border-border bg-canvas px-3 py-1.5 text-xs font-bold tabular-nums text-ink focus:border-terracotta focus:outline-none"
            />
            <button
              type="submit"
              disabled={updatingRadius}
              className="rounded-full border border-terracotta-border bg-terracotta-soft px-3 py-1.5 text-xs font-bold text-terracotta hover:bg-terracotta hover:text-white disabled:opacity-50"
            >
              {updatingRadius ? "..." : "Apply"}
            </button>
          </form>

          <button
            type="button"
            onClick={() => void handleExport("csv")}
            className="inline-flex items-center gap-1 rounded-full bg-veg px-3 py-1.5 text-xs font-bold text-white hover:opacity-90"
          >
            <DownloadSimple size={14} weight="bold" aria-hidden="true" />
            CSV
          </button>
          <button
            type="button"
            onClick={() => void handleExport("json")}
            className="inline-flex items-center gap-1 rounded-full border border-border bg-canvas px-3 py-1.5 text-xs font-bold text-ink hover:border-border-strong"
          >
            <DownloadSimple size={14} weight="bold" aria-hidden="true" />
            JSON
          </button>
        </div>
      </div>

      {/* Feedback banners */}
      {toast && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-2xl border border-veg/25 bg-veg-soft px-4 py-2.5 text-xs font-bold text-veg"
        >
          <CheckCircle size={16} weight="fill" aria-hidden="true" />
          {toast}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-2xl border border-terracotta-border bg-terracotta-soft px-4 py-2.5 text-xs font-semibold text-terracotta"
        >
          <WarningCircle size={16} weight="fill" aria-hidden="true" />
          {error}
        </div>
      )}

      {/* Tabs */}
      <nav
        aria-label="Regional Admin sections"
        className="no-scrollbar flex gap-2 overflow-x-auto pb-1"
      >
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-bold transition ${
              tab === item.id
                ? "border-terracotta bg-terracotta text-white shadow-cta"
                : "border-border bg-surface text-ink-muted hover:border-border-strong"
            }`}
          >
            {item.icon}
            {item.label}
            {item.badge !== undefined && (
              <span
                className={`ml-0.5 rounded-full px-1.5 py-0.5 text-[10px] font-extrabold tabular-nums ${
                  tab === item.id
                    ? "bg-white/20 text-white"
                    : "bg-terracotta-soft text-terracotta"
                }`}
              >
                {item.badge}
              </span>
            )}
          </button>
        ))}
      </nav>

      {/* Active panel */}
      {bootstrapping && !kpis ? (
        <div className="h-64 animate-pulse rounded-3xl border border-border bg-surface" />
      ) : (
        <>
          {tab === "kpis" && <AdminKPIsPanel kpis={kpis} />}
          {tab === "map" && <AdminRegionMap mapData={mapData} />}
          {tab === "verification" && (
            <AdminVerificationPanel messes={messes} onVerify={handleVerify} />
          )}
          {tab === "pricing" && <AdminPricingMonitorPanel monitor={monitor} />}
          {tab === "complaints" && (
            <AdminComplaintsPanel
              complaints={complaints}
              onUpdate={handleComplaintUpdate}
            />
          )}
          {tab === "anomalies" && <AdminAnomaliesPanel report={anomalies} />}
          {tab === "broadcast" && (
            <AdminBroadcastPanel
              regionName={kpis?.region.name ?? "your Region"}
              messes={messes}
              onBroadcast={handleBroadcast}
              onExport={handleExport}
            />
          )}
        </>
      )}
    </div>
  );
}
