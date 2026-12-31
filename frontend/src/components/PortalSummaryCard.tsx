"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { LockKey, WarningCircle } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { fetchAdminSummary, fetchOwnerSummary, isPreviewMode } from "@/lib/api";
import type { AdminSummary, OwnerSummary } from "@/types/auth";

export function PortalSummaryCard({ role }: { role: "owner" | "admin" }) {
  const { user, token, isLoading } = useAuth();
  const preview = isPreviewMode();
  const [ownerSummary, setOwnerSummary] = useState<OwnerSummary | null>(null);
  const [adminSummary, setAdminSummary] = useState<AdminSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      if (preview || !token || !user || user.role !== role) {
        return;
      }
      setError(null);
      try {
        if (role === "owner") {
          const data = await fetchOwnerSummary(token);
          if (!cancelled) setOwnerSummary(data);
        } else {
          const data = await fetchAdminSummary(token);
          if (!cancelled) setAdminSummary(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load portal summary");
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [preview, role, token, user]);

  if (isLoading) {
    return <div className="h-28 animate-pulse rounded-2xl border border-border bg-surface" />;
  }

  if (preview) {
    return (
      <div className="rounded-2xl border border-terracotta-border bg-terracotta-soft p-5 text-sm text-ink-display">
        <p className="font-bold">Connect backend to load live {role === "owner" ? "Mess Owner" : "Regional Admin"} metrics</p>
        <p className="mt-1 text-xs text-ink-muted">
          Set <code className="font-mono font-semibold">NEXT_PUBLIC_API_URL</code> and sign in with a{" "}
          <span className="font-semibold">{role}</span> account. Full workflows ship in issue{" "}
          <span className="font-mono font-bold text-terracotta">{role === "owner" ? "#5" : "#6"}</span>.
        </p>
      </div>
    );
  }

  if (!user || user.role !== role) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-surface p-5 shadow-warm-sm">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-surface-warm text-terracotta">
            <LockKey size={20} weight="fill" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-bold text-ink">
              {user ? `Signed in as ${user.role}` : "Authentication required"}
            </p>
            <p className="text-xs text-ink-muted">
              Sign in with a <span className="font-semibold">{role}</span> account to access this portal.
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

  if (error) {
    return (
      <div className="flex items-center gap-2 rounded-2xl border border-terracotta-border bg-terracotta-soft p-4 text-xs font-semibold text-terracotta">
        <WarningCircle size={18} weight="fill" aria-hidden="true" />
        <span>{error}</span>
      </div>
    );
  }

  if (role === "owner" && ownerSummary) {
    return (
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: "Managed messes", value: ownerSummary.mess_count },
          { label: "Pending proposals", value: ownerSummary.pending_proposal_count },
          { label: "Open complaints", value: ownerSummary.open_complaint_count },
        ].map((item) => (
          <div key={item.label} className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
            <p className="text-xs font-medium text-ink-muted">{item.label}</p>
            <p className="mt-1 text-2xl font-extrabold text-ink tabular-nums">{item.value}</p>
          </div>
        ))}
      </div>
    );
  }

  if (role === "admin" && adminSummary) {
    return (
      <div className="grid grid-cols-3 gap-3">
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <p className="text-xs font-medium text-ink-muted">Assigned region</p>
          <p className="mt-1 text-lg font-extrabold text-ink">
            {adminSummary.region_name ?? "Unassigned"}
          </p>
          {adminSummary.radius_km !== null && (
            <p className="text-xs text-ink-muted tabular-nums">{adminSummary.radius_km} km radius</p>
          )}
        </div>
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <p className="text-xs font-medium text-ink-muted">Region messes</p>
          <p className="mt-1 text-2xl font-extrabold text-ink tabular-nums">{adminSummary.mess_count}</p>
        </div>
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <p className="text-xs font-medium text-ink-muted">Open complaints</p>
          <p className="mt-1 text-2xl font-extrabold text-ink tabular-nums">
            {adminSummary.open_complaint_count}
          </p>
        </div>
      </div>
    );
  }

  return <div className="h-28 animate-pulse rounded-2xl border border-border bg-surface" />;
}
