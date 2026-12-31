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
      <div className="mx-auto w-full max-w-3xl px-4 pt-6 space-y-4">
        <div className="h-72 animate-pulse rounded-3xl bg-surface-warm" />
        <div className="h-10 w-2/3 animate-pulse rounded-xl bg-surface-warm" />
        <div className="h-28 animate-pulse rounded-2xl bg-surface-warm" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-xl px-4 pt-16 text-center">
        <h1 className="text-2xl font-bold text-ink">Unable to load mess</h1>
        <p className="mt-2 text-sm text-ink-muted">{error}</p>
        <Link
          href="/search"
          className="mt-5 inline-flex rounded-full bg-terracotta px-5 py-2.5 text-sm font-bold text-white"
        >
          Back to discovery
        </Link>
      </div>
    );
  }

  if (!mess) {
    return (
      <div className="mx-auto max-w-xl px-4 pt-16 text-center">
        <h1 className="text-2xl font-bold text-ink">Mess not found</h1>
        <p className="mt-2 text-sm text-ink-muted">
          This mess may have moved or is no longer available.
        </p>
        <Link
          href="/search"
          className="mt-5 inline-flex rounded-full bg-terracotta px-5 py-2.5 text-sm font-bold text-white"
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
    <div className="mx-auto w-full max-w-3xl pb-8 md:pt-6 md:px-6">
      {/* Hero Photo Carousel */}
      <div className="relative h-72 w-full overflow-hidden bg-surface-warm sm:h-80 md:rounded-3xl md:shadow-warm-md">
        <img
          src={mess.heroImages[activeImage] ?? mess.thumbnail}
          alt={mess.name}
          className="h-full w-full object-cover"
        />
        <div className="absolute inset-x-0 top-0 flex items-center justify-between p-4">
          <Link
            href="/search"
            aria-label="Back to messes"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-surface/95 text-ink shadow-warm-sm backdrop-blur-sm hover:bg-surface"
          >
            <ArrowLeft size={19} weight="bold" aria-hidden="true" />
          </Link>
          <button
            type="button"
            onClick={() => toggleSaved(mess.id)}
            aria-label={saved ? "Remove from saved" : "Save mess"}
            aria-pressed={saved}
            className={`flex h-10 w-10 items-center justify-center rounded-full bg-surface/95 shadow-warm-sm backdrop-blur-sm hover:bg-surface ${
              saved ? "text-terracotta" : "text-ink"
            }`}
          >
            <Heart size={20} weight={saved ? "fill" : "regular"} aria-hidden="true" />
          </button>
        </div>

        {/* Carousel dots */}
        {mess.heroImages.length > 1 && (
          <div className="absolute bottom-9 left-1/2 flex -translate-x-1/2 items-center gap-1.5">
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

      {/* Overlapping Detail Sheet */}
      <div className="relative -mt-6 rounded-t-3xl bg-canvas px-5 pt-5 md:mt-0 md:rounded-none md:px-1 md:pt-6">
        <div className="flex items-start justify-between gap-3">
          <h1 className="text-[26px] font-extrabold tracking-tight text-ink sm:text-3xl">
            {mess.name}
          </h1>
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-terracotta-soft px-3 py-1 text-xs font-bold text-ink-display tabular-nums">
            <MapPin size={13} weight="fill" className="text-terracotta" aria-hidden="true" />
            {formatDistance(mess.distanceMeters)}
          </span>
        </div>

        <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm tabular-nums">
          <span className="inline-flex items-center gap-1">
            <Star size={16} weight="fill" className="text-amber" aria-hidden="true" />
            <span className="font-bold text-ink">{mess.ratings.overall.toFixed(1)}</span>
            <span className="text-ink-muted">({mess.ratings.reviewCount} verified reviews)</span>
          </span>
          <span className="text-ink-subtle">·</span>
          <span className="text-xs font-medium text-ink-muted">
            {mess.orderCount} orders · {mess.visitCount} verified visits
          </span>
        </div>

        <div className="mt-2 flex items-center gap-1.5 text-sm font-medium">
          <span
            className={`inline-flex items-center gap-1.5 ${
              mess.isOpen ? "text-veg" : "text-ink-muted"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                mess.isOpen ? "bg-veg" : "bg-ink-subtle"
              }`}
            />
            {mess.isOpen ? "Open" : "Closed"}
          </span>
          <span className="text-ink-subtle">·</span>
          <span className="text-ink-muted">
            {mess.isOpen ? `Closes ${mess.closesAt}` : mess.closesAt}
          </span>
        </div>

        {/* Tags */}
        <div className="mt-3 flex flex-wrap gap-2">
          {mess.tags.map((tag, idx) => (
            <span
              key={tag}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                idx === 0 && (mess.dietary === "veg" || mess.dietary === "jain")
                  ? "bg-veg-soft text-veg"
                  : "bg-surface-warm text-ink-muted"
              }`}
            >
              {tag}
            </span>
          ))}
          <span className="rounded-full bg-surface-warm px-3 py-1 text-xs font-semibold text-ink-muted tabular-nums">
            {mess.verifiedItemCount} items verified
          </span>
        </div>

        {/* 3-Action Row */}
        <div className="mt-5 grid grid-cols-3 gap-2.5">
          <a
            href={`tel:${mess.phone.replace(/\s+/g, "")}`}
            className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-border bg-surface py-3 text-xs font-semibold text-ink shadow-warm-sm hover:border-border-strong"
          >
            <Phone size={20} className="text-terracotta" aria-hidden="true" />
            <span>Call</span>
          </a>
          <a
            href={`https://www.google.com/maps/search/?api=1&query=${mess.coordinates.lat},${mess.coordinates.lng}`}
            target="_blank"
            rel="noreferrer"
            className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-border bg-surface py-3 text-xs font-semibold text-ink shadow-warm-sm hover:border-border-strong"
          >
            <NavigationArrow size={20} className="text-terracotta" aria-hidden="true" />
            <span>Directions</span>
          </a>
          <button
            type="button"
            onClick={() => toggleSaved(mess.id)}
            className={`flex flex-col items-center justify-center gap-1 rounded-2xl border py-3 text-xs font-semibold shadow-warm-sm transition-colors ${
              saved
                ? "border-terracotta-border bg-terracotta-soft text-terracotta"
                : "border-border bg-surface text-ink hover:border-border-strong"
            }`}
          >
            <BookmarkSimple
              size={20}
              weight={saved ? "fill" : "regular"}
              className="text-terracotta"
              aria-hidden="true"
            />
            <span>{saved ? "Saved" : "Save"}</span>
          </button>
        </div>

        {/* About this mess */}
        <section className="mt-6">
          <h2 className="text-lg font-bold text-ink">About this mess</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">{mess.about}</p>

          <dl className="mt-4 divide-y divide-border rounded-2xl border border-border bg-surface px-4 shadow-warm-sm">
            <div className="flex items-center justify-between gap-3 py-3 text-sm">
              <dt className="flex items-center gap-2 text-ink-muted">
                <CurrencyInr size={17} className="text-ink-subtle" aria-hidden="true" />
                Price
              </dt>
              <dd className="flex items-center gap-2 font-bold text-ink tabular-nums">
                {hasDiscount && (
                  <span className="text-xs font-medium text-ink-subtle line-through">
                    {formatCurrency(mess.pricing.originalPrice)}
                  </span>
                )}
                <span>{formatCurrency(mess.pricing.finalPrice)} per meal</span>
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

        {/* Coupon transparency */}
        {(mess.pricing.appliedCoupon || mess.pricing.rejectedCoupons.length > 0) && (
          <section className="mt-5 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
            <h2 className="text-sm font-bold text-ink">Coupon-Aware Pricing</h2>
            {mess.pricing.appliedCoupon && (
              <div className="mt-2.5 flex items-center justify-between gap-2 rounded-xl bg-terracotta-soft px-3 py-2 text-xs">
                <div className="flex items-center gap-2 font-semibold text-ink-display">
                  <Tag size={15} weight="fill" className="text-terracotta" aria-hidden="true" />
                  <span className="font-mono font-bold text-terracotta">
                    {mess.pricing.appliedCoupon.code}
                  </span>
                  <span>{mess.pricing.appliedCoupon.title}</span>
                </div>
                <span className="font-bold text-terracotta tabular-nums">
                  −{formatCurrency(mess.pricing.discountAmount)}
                </span>
              </div>
            )}
            {mess.pricing.rejectedCoupons.map((rc) => (
              <div
                key={rc.code}
                className="mt-2 flex items-center justify-between gap-2 rounded-xl bg-surface-warm px-3 py-2 text-xs text-ink-muted"
              >
                <span className="flex items-center gap-1.5">
                  <WarningCircle size={14} aria-hidden="true" />
                  <span className="font-mono font-semibold">{rc.code}</span>
                </span>
                <span>Not applied: {rc.reason}</span>
              </div>
            ))}
          </section>
        )}

        {/* Multi-axis Ratings Breakdown */}
        <section className="mt-5 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-ink">Verified Ratings Breakdown</h2>
            <span className="text-xs font-medium text-ink-muted tabular-nums">
              {mess.ratings.reviewCount} {mess.ratings.reviewCount === 1 ? "review" : "reviews"}
            </span>
          </div>
          <div className="mt-3 space-y-2.5">
            {ratingAxes.map((axis) => (
              <div key={axis.label} className="grid grid-cols-12 items-center gap-2 text-xs">
                <span className="col-span-4 font-medium text-ink-muted">{axis.label}</span>
                <div className="col-span-6 h-2 overflow-hidden rounded-full bg-surface-warm">
                  <div
                    className="h-full rounded-full bg-amber transition-all"
                    style={{ width: `${Math.min(100, (axis.value / 5) * 100)}%` }}
                  />
                </div>
                <span className="col-span-2 text-right font-bold text-ink tabular-nums">
                  {axis.value.toFixed(1)}
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* Weekly Menu Preview */}
        {mess.weeklyMenu.length > 0 && (
          <section className="mt-5 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-ink">Weekly Menu</h2>
              <Link
                href={`/messes/${mess.id}/menu`}
                className="text-xs font-semibold text-terracotta hover:text-terracotta-dark"
              >
                Full menu view
              </Link>
            </div>
            <div
              role="tablist"
              aria-label="Weekly menu preview"
              className="no-scrollbar mt-3 flex gap-1.5 overflow-x-auto pb-1"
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
                    className={`shrink-0 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      selected
                        ? "border-terracotta-border bg-terracotta-soft text-terracotta"
                        : "border-border bg-canvas text-ink-muted hover:text-ink"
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
                  <div className="rounded-xl bg-canvas p-3">
                    <p className="font-bold text-ink">
                      {day.lunch.label}{" "}
                      <span className="font-normal text-ink-muted tabular-nums">
                        ({day.lunch.timeWindow})
                      </span>
                    </p>
                    <p className="mt-1 text-ink-muted">
                      {day.lunch.items.length > 0 ? day.lunch.items.join(", ") : "Not scheduled"}
                    </p>
                  </div>
                  <div className="rounded-xl bg-canvas p-3">
                    <p className="font-bold text-ink">
                      {day.dinner.label}{" "}
                      <span className="font-normal text-ink-muted tabular-nums">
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

        {/* Primary CTAs */}
        <div className="mt-6 grid gap-2.5 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => setOrderSheetOpen(true)}
            className="flex w-full items-center justify-center gap-2 rounded-full bg-terracotta py-3.5 text-[15px] font-bold text-white shadow-cta transition-colors hover:bg-terracotta-dark"
          >
            <Receipt size={18} weight="bold" aria-hidden="true" />
            <span>Order / Subscribe</span>
          </button>
          <Link
            href={`/messes/${mess.id}/menu`}
            className="flex w-full items-center justify-center gap-2 rounded-full border border-terracotta-border bg-terracotta-soft py-3.5 text-[15px] font-bold text-terracotta transition-colors hover:bg-surface"
          >
            <CalendarBlank size={18} weight="bold" aria-hidden="true" />
            <span>View Today&apos;s Menu</span>
          </Link>
        </div>

        {/* QR Visits, Verified Reviews & Complaints */}
        <Suspense fallback={<div className="mt-6 h-32 animate-pulse rounded-2xl bg-surface-warm" />}>
          <MessEngagementSection mess={mess} onMessMutated={() => void loadMess()} />
        </Suspense>

        <OrderSubscribeSheet
          mess={mess}
          open={orderSheetOpen}
          onClose={() => setOrderSheetOpen(false)}
        />
      </div>
    </div>
  );
}
