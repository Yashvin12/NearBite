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
    return <div className="h-28 animate-pulse rounded-2xl border border-border bg-surface-muted" />;
  }

  if (preview) {
    return (
      <div className="rounded-2xl border border-brand-border bg-brand-soft p-4 text-sm text-ink">
        <p className="font-extrabold">
          Connect backend to load live {role === "owner" ? "Mess Owner" : "Regional Admin"} metrics
        </p>
        <p className="mt-1 text-xs text-ink-muted">
          Set <code className="font-mono font-bold">NEXT_PUBLIC_API_URL</code> and sign in with a{" "}
          <span className="font-semibold">{role}</span> account.
        </p>
      </div>
    );
  }

  if (!user || user.role !== role) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-surface p-4">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-muted text-brand">
            <LockKey size={20} weight="fill" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-extrabold text-ink">
              {user ? `Signed in as ${user.role}` : "Authentication required"}
            </p>
            <p className="text-xs text-ink-muted">
              Sign in with a <span className="font-semibold">{role}</span> account to access this portal.
            </p>
          </div>
        </div>
        <Link
          href="/auth"
          className="inline-flex min-h-[44px] items-center rounded-xl bg-brand px-4 text-xs font-bold text-white hover:bg-brand-dark"
        >
          Go to sign in
        </Link>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center gap-2 rounded-2xl border border-brand-border bg-brand-soft p-4 text-xs font-semibold text-brand">
        <WarningCircle size={18} weight="fill" aria-hidden="true" />
        <span>{error}</span>
      </div>
    );
  }

  if (role === "owner" && ownerSummary) {
    return (
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          { label: "Managed messes", value: ownerSummary.mess_count },
          { label: "Pending proposals", value: ownerSummary.pending_proposal_count },
          { label: "Open complaints", value: ownerSummary.open_complaint_count },
        ].map((item) => (
          <div
            key={item.label}
            className="min-w-0 rounded-2xl border border-border bg-surface p-4"
          >
            <p className="truncate text-xs font-semibold text-ink-muted">{item.label}</p>
            <p className="mt-1 text-2xl font-extrabold text-ink tabular-nums">{item.value}</p>
          </div>
        ))}
      </div>
    );
  }

  if (role === "admin" && adminSummary) {
    return (
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="min-w-0 rounded-2xl border border-border bg-surface p-4">
          <p className="truncate text-xs font-semibold text-ink-muted">Assigned region</p>
          <p className="mt-1 truncate text-lg font-extrabold text-ink">
            {adminSummary.region_name ?? "Unassigned"}
          </p>
          {adminSummary.radius_km !== null && (
            <p className="text-xs text-ink-muted tabular-nums">{adminSummary.radius_km} km radius</p>
          )}
        </div>
        <div className="min-w-0 rounded-2xl border border-border bg-surface p-4">
          <p className="truncate text-xs font-semibold text-ink-muted">Region messes</p>
          <p className="mt-1 text-2xl font-extrabold text-ink tabular-nums">
            {adminSummary.mess_count}
          </p>
        </div>
        <div className="min-w-0 rounded-2xl border border-border bg-surface p-4">
          <p className="truncate text-xs font-semibold text-ink-muted">Open complaints</p>
          <p className="mt-1 text-2xl font-extrabold text-ink tabular-nums">
            {adminSummary.open_complaint_count}
          </p>
        </div>
      </div>
    );
  }

  return <div className="h-28 animate-pulse rounded-2xl border border-border bg-surface-muted" />;
}
