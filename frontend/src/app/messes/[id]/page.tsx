"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  BookmarkSimple,
  CalendarBlank,
  Clock,
  CurrencyInr,
  Heart,
  MapPin,
  NavigationArrow,
  Phone,
  Receipt,
  Star,
  Tag,
  WarningCircle,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { MessEngagementSection } from "@/components/MessEngagementSection";
import { useNearBite } from "@/components/NearBiteProvider";
import { OrderSubscribeSheet } from "@/components/OrderSubscribeSheet";
import { fetchMessById } from "@/lib/api";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

export default function MessDetailPage() {
  const params = useParams<{ id: string }>();
  const { token } = useAuth();
  const { isSaved, toggleSaved, userCoords } = useNearBite();
  const [activeImage, setActiveImage] = useState(0);
  const [activeDayKey, setActiveDayKey] = useState("today");
  const [orderSheetOpen, setOrderSheetOpen] = useState(false);
  const [mess, setMess] = useState<RankedMess | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMess = useCallback(async () => {
    setError(null);
    try {
      const item = await fetchMessById(params.id, userCoords, token);
      setMess(item);
      if (item && item.weeklyMenu.length > 0) {
        setActiveDayKey((prev) =>
          item.weeklyMenu.some((d) => d.dayKey === prev) ? prev : item.weeklyMenu[0].dayKey,
        );
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not load mess details.");
    } finally {
      setLoading(false);
    }
  }, [params.id, userCoords, token]);

  useEffect(() => {
    setLoading(true);
    void loadMess();
  }, [loadMess]);

  if (loading) {
    return (
      <div className="mx-auto w-full max-w-3xl space-y-4 px-4 pt-6">
        <div className="h-64 animate-pulse rounded-2xl bg-surface-muted" />
        <div className="h-9 w-2/3 animate-pulse rounded-lg bg-surface-muted" />
        <div className="h-28 animate-pulse rounded-2xl bg-surface-muted" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-xl px-4 pt-16 text-center">
        <h1 className="text-2xl font-extrabold text-ink">Unable to load mess</h1>
        <p className="mt-2 text-sm text-ink-muted">{error}</p>
        <Link
          href="/search"
          className="mt-5 inline-flex min-h-[44px] items-center rounded-xl bg-brand px-5 text-sm font-bold text-white hover:bg-brand-dark"
        >
          Back to discovery
        </Link>
      </div>
    );
  }

  if (!mess) {
    return (
      <div className="mx-auto max-w-xl px-4 pt-16 text-center">
        <h1 className="text-2xl font-extrabold text-ink">Mess not found</h1>
        <p className="mt-2 text-sm text-ink-muted">
          This mess may have moved or is no longer available.
        </p>
        <Link
          href="/search"
          className="mt-5 inline-flex min-h-[44px] items-center rounded-xl bg-brand px-5 text-sm font-bold text-white hover:bg-brand-dark"
        >
          Browse nearby messes
        </Link>
      </div>
    );
  }

  const saved = isSaved(mess.id);
  const hasDiscount = mess.pricing.discountAmount > 0 && mess.pricing.appliedCoupon !== null;

  const ratingAxes = [
    { label: "Taste", value: mess.ratings.taste },
    { label: "Hygiene", value: mess.ratings.hygiene },
    { label: "Quantity", value: mess.ratings.quantity },
    { label: "Affordability", value: mess.ratings.affordability },
  ];

  return (
    <div className="mx-auto w-full max-w-3xl pb-10 md:px-6 md:pt-5">
      {/* Hero Photo Carousel */}
      <div className="relative h-64 w-full overflow-hidden bg-surface-muted sm:h-80 md:rounded-2xl md:border md:border-border">
        <img
          src={mess.heroImages[activeImage] ?? mess.thumbnail}
          alt={mess.name}
          className="h-full w-full object-cover"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 h-20 bg-gradient-to-b from-black/45 to-transparent"
        />
        <div className="absolute inset-x-0 top-0 flex items-center justify-between p-3.5">
          <Link
            href="/search"
            aria-label="Back to messes"
            className="flex h-11 w-11 items-center justify-center rounded-full bg-white/95 text-ink backdrop-blur-sm hover:bg-white"
          >
            <ArrowLeft size={19} weight="bold" aria-hidden="true" />
          </Link>
          <button
            type="button"
            onClick={() => toggleSaved(mess.id)}
            aria-label={saved ? "Remove from saved" : "Save mess"}
            aria-pressed={saved}
            className={`flex h-11 w-11 items-center justify-center rounded-full bg-white/95 backdrop-blur-sm hover:bg-white ${
              saved ? "text-brand" : "text-ink"
            }`}
          >
            <Heart size={20} weight={saved ? "fill" : "bold"} aria-hidden="true" />
          </button>
        </div>

        {/* Carousel dots */}
        {mess.heroImages.length > 1 && (
          <div className="absolute bottom-8 left-1/2 flex -translate-x-1/2 items-center gap-1.5">
            {mess.heroImages.map((_, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setActiveImage(idx)}
                aria-label={`View photo ${idx + 1}`}
                className={`h-1.5 rounded-full transition-all ${
                  idx === activeImage ? "w-5 bg-white" : "w-1.5 bg-white/60"
                }`}
              />
            ))}
          </div>
        )}
      </div>

      {/* Main Content */}
      <div className="relative -mt-4 rounded-t-2xl border-t border-border bg-canvas px-4 pt-5 sm:px-5 md:mt-0 md:rounded-none md:border-t-0 md:px-0 md:pt-5">
        {/* Title + Solid Rating Badge */}
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-[24px] font-extrabold leading-tight tracking-tight text-ink sm:text-[28px]">
              {mess.name}
            </h1>
            <p className="mt-1 text-[13px] font-medium text-ink-muted">
              {mess.tags.join(" · ")}
              <span className="tabular-nums"> · {mess.verifiedItemCount} verified Menu Items</span>
            </p>
          </div>
          <div className="shrink-0 text-right">
            <span className="inline-flex items-center gap-1 rounded-lg bg-veg px-2 py-1 text-[14px] font-extrabold text-white tabular-nums">
              {mess.ratings.overall.toFixed(1)}
              <Star size={13} weight="fill" aria-hidden="true" />
            </span>
            <p className="mt-1 text-[11px] font-semibold text-ink-muted tabular-nums">
              {mess.ratings.reviewCount} reviews
            </p>
          </div>
        </div>

        {/* Distance & Open Status Line */}
        <div className="mt-3 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[13px] font-semibold tabular-nums">
          <span className={mess.isOpen ? "text-veg" : "text-ink-muted"}>
            {mess.isOpen ? "Open Now" : "Closed"}
          </span>
          <span className="text-ink-subtle" aria-hidden="true">·</span>
          <span className="text-ink-muted">
            {mess.isOpen ? `Closes ${mess.closesAt}` : mess.closesAt}
          </span>
          <span className="text-ink-subtle" aria-hidden="true">·</span>
          <span className="inline-flex items-center gap-1 text-ink">
            <MapPin size={14} weight="fill" className="text-brand" aria-hidden="true" />
            {formatDistance(mess.distanceMeters)} away
          </span>
        </div>

        {/* Verified Activity Strip */}
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span
            className={`rounded-md px-2 py-0.5 text-[11px] font-bold capitalize ${
              mess.dietary === "non-veg"
                ? "bg-brand-soft text-brand"
                : mess.dietary === "jain"
                  ? "bg-amber-soft text-ink"
                  : "bg-veg-soft text-veg"
            }`}
          >
            {mess.dietary === "veg" ? "Pure Veg" : mess.dietary}
          </span>
          <span className="rounded-md bg-surface-muted px-2 py-0.5 text-[11px] font-semibold text-ink-muted tabular-nums">
            {mess.visitCount} Verified Visits
          </span>
          <span className="rounded-md bg-surface-muted px-2 py-0.5 text-[11px] font-semibold text-ink-muted tabular-nums">
            {mess.orderCount} Orders
          </span>
        </div>

        {/* Discovery-First Primary Actions Row */}
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          <a
            href={`https://www.google.com/maps/search/?api=1&query=${mess.coordinates.lat},${mess.coordinates.lng}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-[48px] items-center justify-center gap-1.5 rounded-xl bg-brand px-3 text-xs font-bold text-white transition-colors hover:bg-brand-dark"
          >
            <NavigationArrow size={17} weight="fill" aria-hidden="true" />
            <span>Directions</span>
          </a>
          <a
            href={`tel:${mess.phone.replace(/\s+/g, "")}`}
            className="inline-flex min-h-[48px] items-center justify-center gap-1.5 rounded-xl border border-border bg-surface px-3 text-xs font-bold text-ink transition-colors hover:bg-surface-subtle"
          >
            <Phone size={17} weight="bold" className="text-brand" aria-hidden="true" />
            <span>Call</span>
          </a>
          <Link
            href={`/messes/${mess.id}/menu`}
            className="inline-flex min-h-[48px] items-center justify-center gap-1.5 rounded-xl border border-border bg-surface px-3 text-xs font-bold text-ink transition-colors hover:bg-surface-subtle"
          >
            <CalendarBlank size={17} weight="bold" className="text-brand" aria-hidden="true" />
            <span>Weekly Menu</span>
          </Link>
          <button
            type="button"
            onClick={() => toggleSaved(mess.id)}
            aria-pressed={saved}
            className={`inline-flex min-h-[48px] items-center justify-center gap-1.5 rounded-xl border px-3 text-xs font-bold transition-colors ${
              saved
                ? "border-brand-border bg-brand-soft text-brand"
                : "border-border bg-surface text-ink hover:bg-surface-subtle"
            }`}
          >
            <BookmarkSimple
              size={17}
              weight={saved ? "fill" : "bold"}
              aria-hidden="true"
            />
            <span>{saved ? "Saved" : "Save"}</span>
          </button>
        </div>

        {/* Coupon-Aware Pricing (Zomato-style horizontal dashed Coupon cards) */}
        <section className="mt-5 rounded-2xl border border-border bg-surface p-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h2 className="text-[15px] font-extrabold text-ink">
                Thali Pricing &amp; Coupons
              </h2>
              <p className="text-[12px] text-ink-muted">{mess.signatureThaliName}</p>
            </div>
            <div className="text-right tabular-nums">
              {hasDiscount && (
                <span className="mr-1.5 text-xs font-medium text-ink-subtle line-through">
                  {formatCurrency(mess.pricing.originalPrice)}
                </span>
              )}
              <span className="text-[22px] font-extrabold text-ink">
                {formatCurrency(mess.pricing.finalPrice)}
              </span>
              <span className="ml-1 text-xs font-medium text-ink-muted">/ meal</span>
            </div>
          </div>

          {(mess.pricing.appliedCoupon || mess.pricing.rejectedCoupons.length > 0) && (
            <div className="mt-3 space-y-2">
              {mess.pricing.appliedCoupon && (
                <div className="flex items-center justify-between gap-3 rounded-xl border border-dashed border-brand-border bg-brand-soft px-3.5 py-2.5">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand text-white">
                      <Tag size={15} weight="fill" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate font-mono text-[12px] font-bold text-brand">
                        {mess.pricing.appliedCoupon.code}
                      </p>
                      <p className="truncate text-[11px] font-medium text-ink">
                        {mess.pricing.appliedCoupon.title}
                      </p>
                    </div>
                  </div>
                  <div className="shrink-0 text-right tabular-nums">
                    <p className="text-[13px] font-extrabold text-brand">
                      −{formatCurrency(mess.pricing.discountAmount)}
                    </p>
                    <p className="text-[10px] font-bold uppercase text-veg">Applied</p>
                  </div>
                </div>
              )}

              {mess.pricing.rejectedCoupons.map((rc) => (
                <div
                  key={rc.code}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-dashed border-border bg-surface-subtle px-3 py-2 text-xs text-ink-muted"
                >
                  <span className="inline-flex items-center gap-1.5 font-mono font-bold text-ink">
                    <WarningCircle size={14} className="text-ink-subtle" aria-hidden="true" />
                    {rc.code}
                  </span>
                  <span className="text-[11px]">Not eligible: {rc.reason}</span>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* About & Practical Info */}
        <section className="mt-5">
          <h2 className="text-[16px] font-extrabold text-ink">About this Mess</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">{mess.about}</p>

          <dl className="mt-3.5 divide-y divide-border rounded-2xl border border-border bg-surface px-4">
            <div className="flex items-center justify-between gap-3 py-3 text-sm">
              <dt className="flex items-center gap-2 text-ink-muted">
                <CurrencyInr size={17} className="text-ink-subtle" aria-hidden="true" />
                Effective Price
              </dt>
              <dd className="font-extrabold text-ink tabular-nums">
                {formatCurrency(mess.pricing.finalPrice)} / meal
              </dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-3 text-sm">
              <dt className="flex items-center gap-2 text-ink-muted">
                <CalendarBlank size={17} className="text-ink-subtle" aria-hidden="true" />
                Meal plan
              </dt>
              <dd className="font-semibold text-ink">{mess.mealPlan}</dd>
            </div>
            <div className="flex items-center justify-between gap-3 py-3 text-sm">
              <dt className="flex items-center gap-2 text-ink-muted">
                <Clock size={17} className="text-ink-subtle" aria-hidden="true" />
                Timings
              </dt>
              <dd className="font-semibold text-ink tabular-nums">{mess.timings}</dd>
            </div>
          </dl>
        </section>

        {/* 4-Axis Verified Ratings Breakdown */}
        <section className="mt-5 rounded-2xl border border-border bg-surface p-4">
          <div className="flex items-center justify-between">
            <h2 className="text-[15px] font-extrabold text-ink">
              Verified Review Breakdown
            </h2>
            <span className="text-xs font-semibold text-ink-muted tabular-nums">
              {mess.ratings.reviewCount} {mess.ratings.reviewCount === 1 ? "review" : "reviews"}
            </span>
          </div>
          <div className="mt-3.5 space-y-2.5">
            {ratingAxes.map((axis) => (
              <div key={axis.label} className="grid grid-cols-12 items-center gap-2 text-xs">
                <span className="col-span-4 font-semibold text-ink-muted">{axis.label}</span>
                <div className="col-span-6 h-2 overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className="h-full rounded-full bg-veg transition-all"
                    style={{ width: `${Math.min(100, (axis.value / 5) * 100)}%` }}
                  />
                </div>
                <span className="col-span-2 text-right font-extrabold text-ink tabular-nums">
                  {axis.value.toFixed(1)}
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* Weekly Menu Preview */}
        {mess.weeklyMenu.length > 0 && (
          <section className="mt-5 rounded-2xl border border-border bg-surface p-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-[15px] font-extrabold text-ink">Weekly Menu</h2>
              <Link
                href={`/messes/${mess.id}/menu`}
                className="inline-flex min-h-[36px] items-center text-xs font-bold text-brand hover:text-brand-dark"
              >
                Full menu view
              </Link>
            </div>
            <div
              role="tablist"
              aria-label="Weekly menu preview"
              className="no-scrollbar mt-2.5 flex gap-1.5 overflow-x-auto pb-1"
            >
              {mess.weeklyMenu.map((day) => {
                const selected = day.dayKey === activeDayKey;
                return (
                  <button
                    key={day.dayKey}
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    onClick={() => setActiveDayKey(day.dayKey)}
                    className={`min-h-[40px] shrink-0 rounded-lg border px-3 text-xs font-bold transition-colors ${
                      selected
                        ? "border-brand-border bg-brand-soft text-brand"
                        : "border-border bg-surface-subtle text-ink-muted hover:text-ink"
                    }`}
                  >
                    {day.dayShort}
                  </button>
                );
              })}
            </div>
            {(() => {
              const day =
                mess.weeklyMenu.find((d) => d.dayKey === activeDayKey) ?? mess.weeklyMenu[0];
              return (
                <div className="mt-3 space-y-2 text-xs">
                  <div className="rounded-xl bg-surface-subtle p-3">
                    <p className="font-bold text-ink">
                      {day.lunch.label}{" "}
                      <span className="font-medium text-ink-muted tabular-nums">
                        ({day.lunch.timeWindow})
                      </span>
                    </p>
                    <p className="mt-1 text-ink-muted">
                      {day.lunch.items.length > 0 ? day.lunch.items.join(", ") : "Not scheduled"}
                    </p>
                  </div>
                  <div className="rounded-xl bg-surface-subtle p-3">
                    <p className="font-bold text-ink">
                      {day.dinner.label}{" "}
                      <span className="font-medium text-ink-muted tabular-nums">
                        ({day.dinner.timeWindow})
                      </span>
                    </p>
                    <p className="mt-1 text-ink-muted">
                      {day.dinner.items.length > 0 ? day.dinner.items.join(", ") : "Not scheduled"}
                    </p>
                  </div>
                </div>
              );
            })()}
          </section>
        )}

        {/* QR Visits, Verified Reviews & Complaints */}
        <Suspense fallback={<div className="mt-5 h-32 animate-pulse rounded-2xl bg-surface-muted" />}>
          <MessEngagementSection mess={mess} onMessMutated={() => void loadMess()} />
        </Suspense>

        {/* Secondary Order / Subscription Action (demoted below discovery) */}
        <section className="mt-5 flex flex-col justify-between gap-3 rounded-2xl border border-border bg-surface-subtle p-4 sm:flex-row sm:items-center">
          <div className="min-w-0">
            <h2 className="text-sm font-extrabold text-ink">
              Want to log an Order or meal plan?
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              Optional server-validated Order or weekly/monthly Subscription at {mess.name}.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setOrderSheetOpen(true)}
            className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-1.5 rounded-xl border border-brand-border bg-surface px-4 text-xs font-bold text-brand transition-colors hover:bg-brand-soft"
          >
            <Receipt size={16} weight="bold" aria-hidden="true" />
            <span>Order / Subscribe</span>
          </button>
        </section>

        <OrderSubscribeSheet
          mess={mess}
          open={orderSheetOpen}
          onClose={() => setOrderSheetOpen(false)}
        />
      </div>
    </div>
  );
}
