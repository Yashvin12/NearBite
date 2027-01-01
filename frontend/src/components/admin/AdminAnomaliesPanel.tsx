"use client";

import { useState } from "react";
import { ShieldWarning, Warning, WarningCircle } from "@phosphor-icons/react";
import type { AdminAnomaliesReport, AnomalySeverity } from "@/types/admin";

const SEVERITY_STYLE: Record<AnomalySeverity, string> = {
  high: "bg-terracotta text-white",
  medium: "bg-amber-soft text-amber border border-amber/30",
  low: "bg-surface-warm text-ink-muted border border-border",
};

const TYPE_LABEL: Record<string, string> = {
  price_spike: "Price Spike",
  price_drop: "Price Drop",
  review_burst: "Review Burst",
  duplicate_review: "Duplicate Review",
  coupon_abuse: "Coupon Abuse",
  complaint_cluster: "Complaint Cluster",
};

export function AdminAnomaliesPanel({
  report,
}: {
  report: AdminAnomaliesReport | null;
}) {
  const [severityFilter, setSeverityFilter] = useState<AnomalySeverity | "all">("all");
  const [typeFilter, setTypeFilter] = useState<string>("all");

  if (!report) {
    return <div className="h-56 animate-pulse rounded-2xl border border-border bg-surface" />;
  }

  const types = Object.keys(report.summary.by_type).sort();
  const filtered = report.anomalies.filter((a) => {
    if (severityFilter !== "all" && a.severity !== severityFilter) return false;
    if (typeFilter !== "all" && a.alert_type !== typeFilter) return false;
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Summary row */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Total Alerts
          </p>
          <p className="mt-1 text-2xl font-extrabold text-ink-display tabular-nums">
            {report.summary.total}
          </p>
        </div>
        <div className="rounded-2xl border border-terracotta-border bg-terracotta-soft p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-terracotta">
            High Severity
          </p>
          <p className="mt-1 text-2xl font-extrabold text-terracotta tabular-nums">
            {report.summary.high}
          </p>
        </div>
        <div className="rounded-2xl border border-amber/30 bg-amber-soft/60 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-amber">
            Medium Severity
          </p>
          <p className="mt-1 text-2xl font-extrabold text-amber tabular-nums">
            {report.summary.medium}
          </p>
        </div>
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Complaint Categories
          </p>
          <p className="mt-1 text-2xl font-extrabold text-ink-display tabular-nums">
            {report.complaint_categories.length}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap gap-1.5">
          {(["all", "high", "medium", "low"] as const).map((sev) => (
            <button
              key={sev}
              type="button"
              onClick={() => setSeverityFilter(sev)}
              className={`rounded-full border px-3 py-1.5 text-xs font-semibold capitalize transition ${
                severityFilter === sev
                  ? "border-terracotta bg-terracotta text-white"
                  : "border-border bg-surface text-ink-muted hover:border-border-strong"
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
        <select
          aria-label="Filter anomaly alerts by type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-full border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink focus:border-terracotta focus:outline-none"
        >
          <option value="all">All alert types</option>
          {types.map((t) => (
            <option key={t} value={t}>
              {TYPE_LABEL[t] ?? t} ({report.summary.by_type[t]})
            </option>
          ))}
        </select>
      </div>

      {/* Alerts list */}
      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
          No Anomaly Alerts match the current filters.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((alert) => (
            <article
              key={alert.id}
              className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
            >
              <div className="flex items-start gap-3">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-terracotta-soft text-terracotta">
                  {alert.severity === "high" ? (
                    <ShieldWarning size={20} weight="fill" aria-hidden="true" />
                  ) : alert.severity === "medium" ? (
                    <Warning size={20} weight="fill" aria-hidden="true" />
                  ) : (
                    <WarningCircle size={20} weight="fill" aria-hidden="true" />
                  )}
                </span>
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${SEVERITY_STYLE[alert.severity]}`}
                    >
                      {alert.severity}
                    </span>
                    <span className="rounded-full bg-surface-warm px-2 py-0.5 text-[10px] font-bold uppercase text-ink-muted">
                      {TYPE_LABEL[alert.alert_type] ?? alert.alert_type}
                    </span>
                    <span className="text-[11px] text-ink-subtle tabular-nums">
                      {new Date(alert.detected_at).toLocaleString("en-IN")}
                    </span>
                  </div>
                  <h3 className="text-sm font-bold text-ink-display">{alert.title}</h3>
                  <p className="text-xs text-ink-muted">{alert.description}</p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {Object.entries(alert.evidence).map(([key, val]) => (
                      <span
                        key={key}
                        className="rounded-lg border border-border bg-canvas px-2 py-0.5 font-mono text-[10px] text-ink-muted"
                      >
                        {key}:{" "}
                        <strong className="text-ink">
                          {Array.isArray(val) ? val.join(", ") : String(val)}
                        </strong>
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Categorized Complaints Breakdown */}
      <section className="space-y-2.5">
        <h2 className="text-sm font-bold text-ink-display">
          Categorized Complaint Summary
        </h2>
        {report.complaint_categories.length === 0 ? (
          <p className="text-xs text-ink-muted">No complaints recorded in this Region.</p>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {report.complaint_categories.map((cat) => (
              <div
                key={cat.category}
                className="rounded-2xl border border-border bg-surface p-3.5 shadow-warm-sm"
              >
                <p className="text-xs font-bold uppercase tracking-wide text-ink-display">
                  {cat.category}
                </p>
                <p className="mt-1 text-xl font-extrabold text-ink tabular-nums">
                  {cat.total_count}
                </p>
                <p className="text-[11px] text-ink-muted tabular-nums">
                  {cat.open_count} open · {cat.resolved_count} resolved
                </p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
