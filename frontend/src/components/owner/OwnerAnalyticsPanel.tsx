"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Star,
  Tag,
  TrendUp,
  WarningCircle,
} from "@phosphor-icons/react";
import type { OwnerAnalytics } from "@/types/owner";

function formatInr(amount: number): string {
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export function OwnerAnalyticsPanel({ analytics }: { analytics: OwnerAnalytics | null }) {
  if (!analytics) {
    return (
      <div className="grid gap-3 sm:grid-cols-4">
        {[1, 2, 3, 4].map((idx) => (
          <div
            key={idx}
            className="h-24 animate-pulse rounded-2xl border border-border bg-surface"
          />
        ))}
      </div>
    );
  }

  const ratingChartData = [
    { axis: "Taste", score: analytics.rating_axes.taste },
    { axis: "Hygiene", score: analytics.rating_axes.hygiene },
    { axis: "Quantity", score: analytics.rating_axes.quantity },
    { axis: "Afford.", score: analytics.rating_axes.affordability },
  ];

  const kpis = [
    { label: "Today's Revenue", value: formatInr(analytics.today_revenue), sub: `${analytics.scope_name}` },
    { label: "Weekly Revenue", value: formatInr(analytics.weekly_revenue), sub: "Last 7 days" },
    { label: "Monthly Revenue", value: formatInr(analytics.monthly_revenue), sub: `Net est. ${formatInr(analytics.net_estimated_margin_30d)}` },
    { label: "Total Orders", value: String(analytics.total_orders), sub: `${analytics.completed_orders} completed · ${analytics.cancelled_orders} cancelled` },
    { label: "Coupon Redemptions", value: String(analytics.coupon_redemptions_count), sub: `${formatInr(analytics.coupon_discount_total)} discounted` },
    { label: "Average Rating", value: analytics.review_count > 0 ? analytics.average_rating.toFixed(1) : "—", sub: `${analytics.review_count} verified reviews` },
    { label: "Active Subscriptions", value: String(analytics.active_subscriptions_count), sub: `${formatInr(analytics.subscription_revenue_estimate)} cycle value` },
    { label: "Complaints", value: `${analytics.open_complaints} open`, sub: `${analytics.resolved_complaints} resolved · ${analytics.low_stock_count} low stock` },
  ];

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {kpis.map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
          >
            <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
              {kpi.label}
            </p>
            <p className="mt-1.5 text-2xl font-extrabold text-ink-display tabular-nums">
              {kpi.value}
            </p>
            <p className="mt-0.5 text-[11px] text-ink-subtle tabular-nums">{kpi.sub}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex items-center justify-between rounded-2xl border border-veg/25 bg-veg-soft/50 p-4">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wide text-veg">
              Most Ordered Thali
            </p>
            <p className="mt-1 text-base font-bold text-ink">
              {analytics.most_ordered_thali?.name ?? "No orders yet"}
            </p>
          </div>
          {analytics.most_ordered_thali && (
            <span className="inline-flex items-center gap-1 rounded-full bg-surface px-3 py-1 text-xs font-bold text-veg tabular-nums">
              <TrendUp size={14} weight="bold" aria-hidden="true" />
              {analytics.most_ordered_thali.order_count} orders
            </span>
          )}
        </div>

        <div className="flex items-center justify-between rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wide text-ink-muted">
              Least Ordered Thali
            </p>
            <p className="mt-1 text-base font-bold text-ink">
              {analytics.least_ordered_thali?.name ?? "No thalis yet"}
            </p>
          </div>
          {analytics.least_ordered_thali && (
            <span className="inline-flex items-center gap-1 rounded-full bg-surface-warm px-3 py-1 text-xs font-bold text-ink-muted tabular-nums">
              <Tag size={14} weight="bold" aria-hidden="true" />
              {analytics.least_ordered_thali.order_count} orders
            </span>
          )}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-bold text-ink-display">
              14-Day Revenue vs Expenses
            </h3>
            <span className="text-[11px] text-ink-muted">INR</span>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={analytics.daily_revenue_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#5E626E" }} />
                <YAxis tick={{ fontSize: 11, fill: "#5E626E" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1px solid #E5E7EB",
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="revenue"
                  name="Revenue"
                  stroke="#D22F3C"
                  fill="#FFF1F2"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="expenses"
                  name="Expenses"
                  stroke="#D97706"
                  fill="#FEF3C7"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-bold text-ink-display">Orders by Thali</h3>
            <span className="text-[11px] text-ink-muted tabular-nums">
              {analytics.thali_breakdown.length} thalis
            </span>
          </div>
          {analytics.thali_breakdown.length === 0 ? (
            <div className="flex h-64 items-center justify-center text-xs text-ink-muted">
              Add thalis to view order distribution.
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.thali_breakdown} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                  <XAxis type="number" tick={{ fontSize: 11, fill: "#5E626E" }} allowDecimals={false} />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={120}
                    tick={{ fontSize: 11, fill: "#1C1C1C" }}
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 12,
                      border: "1px solid #E5E7EB",
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="order_count" name="Orders" fill="#1F7A46" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <div className="mb-3 flex items-center gap-1.5">
            <Star size={16} weight="fill" className="text-amber" aria-hidden="true" />
            <h3 className="text-sm font-bold text-ink-display">
              Verified Review Breakdown
            </h3>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ratingChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="axis" tick={{ fontSize: 11, fill: "#5E626E" }} />
                <YAxis domain={[0, 5]} tick={{ fontSize: 11, fill: "#5E626E" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1px solid #E5E7EB",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="score" name="Rating (1-5)" fill="#D97706" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <div className="mb-3 flex items-center gap-1.5">
            <WarningCircle size={16} weight="fill" className="text-terracotta" aria-hidden="true" />
            <h3 className="text-sm font-bold text-ink-display">Complaints by Status</h3>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.complaint_status_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="status" tick={{ fontSize: 11, fill: "#5E626E" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#5E626E" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1px solid #E5E7EB",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" name="Complaints" fill="#D22F3C" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
