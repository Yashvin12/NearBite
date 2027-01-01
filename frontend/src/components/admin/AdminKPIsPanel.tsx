"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  BowlFood,
  ChartLineUp,
  ShieldCheck,
  Storefront,
  Tag,
} from "@phosphor-icons/react";
import type { AdminKPIs } from "@/types/admin";

function formatInr(amount: number): string {
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

interface StatItem {
  label: string;
  value: string;
  sub?: string;
}

function KpiCard({ item }: { item: StatItem }) {
  return (
    <div className="rounded-2xl border border-border bg-surface p-3.5 shadow-warm-sm">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
        {item.label}
      </p>
      <p className="mt-1 text-xl font-extrabold text-ink-display tabular-nums sm:text-2xl">
        {item.value}
      </p>
      {item.sub && (
        <p className="mt-0.5 text-[11px] text-ink-subtle tabular-nums">{item.sub}</p>
      )}
    </div>
  );
}

function SectionHeader({
  icon,
  title,
  subtitle,
}: {
  icon: React.ReactNode;
  title: string;
  subtitle: string;
}) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-terracotta-soft text-terracotta">
        {icon}
      </span>
      <div>
        <h2 className="text-sm font-bold text-ink-display">{title}</h2>
        <p className="text-xs text-ink-muted">{subtitle}</p>
      </div>
    </div>
  );
}

export function AdminKPIsPanel({ kpis }: { kpis: AdminKPIs | null }) {
  if (!kpis) {
    return (
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[1, 2, 3, 4, 5, 6, 7, 8].map((idx) => (
          <div
            key={idx}
            className="h-24 animate-pulse rounded-2xl border border-border bg-surface"
          />
        ))}
      </div>
    );
  }

  const { food, business, offer, activity, quality } = kpis;

  const ratingData = [
    { axis: "Taste", score: quality.avg_taste },
    { axis: "Hygiene", score: quality.avg_hygiene },
    { axis: "Quantity", score: quality.avg_quantity },
    { axis: "Afford.", score: quality.avg_affordability },
  ];

  const dietData = [
    { name: "Veg", count: food.veg_thali_count, color: "#1F7A46" },
    { name: "Jain", count: food.jain_thali_count, color: "#D97706" },
    { name: "Non-Veg", count: food.non_veg_thali_count, color: "#D22F3C" },
  ];

  const complaintCategoryData = quality.complaints_by_category.map((row) => ({
    category: row.category.charAt(0).toUpperCase() + row.category.slice(1),
    open: row.open_count,
    resolved: row.resolved_count,
  }));

  return (
    <div className="space-y-6">
      {/* 1. Food KPIs */}
      <section className="space-y-3">
        <SectionHeader
          icon={<BowlFood size={18} weight="fill" aria-hidden="true" />}
          title="Food & Affordability KPIs"
          subtitle="Computed across verified Thali compositions and Coupon-adjusted Effective Prices"
        />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <KpiCard
            item={{
              label: "Total Thalis",
              value: String(food.total_thalis),
              sub: `${food.available_thalis} available now`,
            }}
          />
          <KpiCard
            item={{
              label: "Avg Original Price",
              value: formatInr(food.avg_original_price),
              sub: "Before coupons",
            }}
          />
          <KpiCard
            item={{
              label: "Avg Effective Price",
              value: formatInr(food.avg_effective_price),
              sub: "After best eligible coupon",
            }}
          />
          <KpiCard
            item={{
              label: "Affordable (≤ ₹90)",
              value: String(food.affordable_thali_count),
              sub: `${food.veg_thali_count} Veg · ${food.jain_thali_count} Jain · ${food.non_veg_thali_count} Non-Veg`,
            }}
          />
          <KpiCard
            item={{
              label: "5+ Verified Items",
              value: String(food.verified_5_plus_item_thali_count),
              sub: `Avg ${food.avg_verified_items_per_thali.toFixed(1)} items / thali`,
            }}
          />
        </div>
      </section>

      {/* 2. Business KPIs */}
      <section className="space-y-3">
        <SectionHeader
          icon={<Storefront size={18} weight="fill" aria-hidden="true" />}
          title="Business KPIs"
          subtitle={`Messes, verification pipeline, GMV, and subscriptions inside ${kpis.region.radius_km} km`}
        />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <KpiCard
            item={{
              label: "Messes in Radius",
              value: String(business.total_messes),
              sub: `${business.open_messes} open · ${business.inactive_messes} closed`,
            }}
          />
          <KpiCard
            item={{
              label: "Verified Messes",
              value: String(business.verified_messes),
              sub: `${business.pending_verification_messes} pending · ${business.rejected_messes} rejected`,
            }}
          />
          <KpiCard
            item={{
              label: "Regional GMV",
              value: formatInr(business.total_gmv),
              sub: `${business.completed_orders} completed / ${business.total_orders} total orders`,
            }}
          />
          <KpiCard
            item={{
              label: "Active Subscriptions",
              value: String(business.active_subscriptions),
              sub: `${business.cancelled_orders} cancelled orders`,
            }}
          />
          <KpiCard
            item={{
              label: "Owner Expenses (30d)",
              value: formatInr(business.total_expenses_30d),
              sub: "Reported daily expenses",
            }}
          />
        </div>
      </section>

      {/* 3. Offer & 4. Activity */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="space-y-3">
          <SectionHeader
            icon={<Tag size={18} weight="fill" aria-hidden="true" />}
            title="Offer & Coupon KPIs"
            subtitle="Active eligibility and real redemption totals"
          />
          <div className="grid grid-cols-2 gap-3">
            <KpiCard
              item={{
                label: "Active Coupons",
                value: String(offer.active_coupons),
                sub: `${offer.expired_or_exhausted_coupons} expired/exhausted`,
              }}
            />
            <KpiCard
              item={{
                label: "Redemptions",
                value: String(offer.total_coupon_redemptions),
                sub: `${offer.messes_with_active_offers} messes with active Coupons`,
              }}
            />
            <KpiCard
              item={{
                label: "Total Discount Given",
                value: formatInr(offer.total_discount_given),
                sub: "Verified redemptions",
              }}
            />
            <KpiCard
              item={{
                label: "Avg Discount / Use",
                value: formatInr(offer.avg_discount_per_redemption),
                sub: `${offer.total_coupons} total coupons`,
              }}
            />
          </div>
        </section>

        <section className="space-y-3">
          <SectionHeader
            icon={<ChartLineUp size={18} weight="fill" aria-hidden="true" />}
            title="Activity KPIs"
            subtitle="Verified customer orders, QR visits, and owner AI queue"
          />
          <div className="grid grid-cols-2 gap-3">
            <KpiCard
              item={{
                label: "Orders (7d / 30d)",
                value: `${activity.orders_last_7d} / ${activity.orders_last_30d}`,
                sub: "Real relational order rows",
              }}
            />
            <KpiCard
              item={{
                label: "Verified Visits",
                value: String(activity.verified_visits_total),
                sub: `${activity.verified_visits_last_30d} in last 30 days`,
              }}
            />
            <KpiCard
              item={{
                label: "Active Customers (30d)",
                value: String(activity.active_customers_30d),
                sub: `${activity.active_favourites_count} saved favourites`,
              }}
            />
            <KpiCard
              item={{
                label: "Pending AI Proposals",
                value: String(activity.pending_change_proposals),
                sub: "Awaiting owner approval",
              }}
            />
          </div>
        </section>
      </div>

      {/* 5. Quality KPIs */}
      <section className="space-y-3">
        <SectionHeader
          icon={<ShieldCheck size={18} weight="fill" aria-hidden="true" />}
          title="Quality & Trust KPIs"
          subtitle="Verified multi-axis reviews and complaint resolution rates"
        />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <KpiCard
            item={{
              label: "Avg Overall Rating",
              value:
                quality.total_verified_reviews > 0
                  ? quality.avg_overall_rating.toFixed(2)
                  : "—",
              sub: `${quality.total_verified_reviews} verified reviews`,
            }}
          />
          <KpiCard
            item={{
              label: "Open Complaints",
              value: String(quality.open_complaints + quality.investigating_complaints),
              sub: `${quality.open_complaints} open · ${quality.investigating_complaints} investigating`,
            }}
          />
          <KpiCard
            item={{
              label: "Resolved / Dismissed",
              value: String(quality.resolved_complaints + quality.dismissed_complaints),
              sub: `${quality.total_complaints} total complaints`,
            }}
          />
          <KpiCard
            item={{
              label: "Resolution Rate",
              value: `${quality.complaint_resolution_rate.toFixed(1)}%`,
              sub: "Closed vs total complaints",
            }}
          />
        </div>
      </section>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <h3 className="text-xs font-bold uppercase tracking-wide text-ink-muted">
            Verified Rating Axes (out of 5)
          </h3>
          <div className="mt-3 h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ratingData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="axis" tick={{ fontSize: 11, fill: "#5E626E" }} />
                <YAxis domain={[0, 5]} tick={{ fontSize: 11, fill: "#5E626E" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1px solid #E5E7EB",
                    background: "#FFFFFF",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="score" fill="#D22F3C" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <h3 className="text-xs font-bold uppercase tracking-wide text-ink-muted">
            Thali Dietary Mix
          </h3>
          <div className="mt-3 h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dietData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#5E626E" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#5E626E" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1px solid #E5E7EB",
                    background: "#FFFFFF",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" radius={[8, 8, 0, 0]}>
                  {dietData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <h3 className="text-xs font-bold uppercase tracking-wide text-ink-muted">
            Complaints by Category
          </h3>
          {complaintCategoryData.length === 0 ? (
            <div className="mt-3 flex h-52 items-center justify-center text-xs text-ink-muted">
              No complaints recorded in this Region yet.
            </div>
          ) : (
            <div className="mt-3 h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={complaintCategoryData}
                  margin={{ top: 8, right: 8, left: -20, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                  <XAxis dataKey="category" tick={{ fontSize: 11, fill: "#5E626E" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#5E626E" }} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 12,
                      border: "1px solid #E5E7EB",
                      background: "#FFFFFF",
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="open" name="Open" stackId="a" fill="#D22F3C" />
                  <Bar
                    dataKey="resolved"
                    name="Resolved"
                    stackId="a"
                    fill="#1F7A46"
                    radius={[8, 8, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
