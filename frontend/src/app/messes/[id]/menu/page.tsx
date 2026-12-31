"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, BowlFood, CheckCircle, Leaf, X } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { useNearBite } from "@/components/NearBiteProvider";
import { fetchMessById } from "@/lib/api";
import { formatCurrency } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

export default function MessMenuPage() {
  const params = useParams<{ id: string }>();
  const { token } = useAuth();
  const { userCoords } = useNearBite();
  const [mess, setMess] = useState<RankedMess | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedDayKey, setSelectedDayKey] = useState("today");
  const [joinOpen, setJoinOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchMessById(params.id, userCoords, token)
      .then((item) => {
        if (!cancelled) {
          setMess(item);
          if (item && item.weeklyMenu.length > 0) {
            setSelectedDayKey(item.weeklyMenu[0].dayKey);
          }
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load weekly menu.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [params.id, userCoords, token]);

  if (loading) {
    return (
      <div className="mx-auto w-full max-w-3xl px-4 pt-6 space-y-4">
        <div className="h-10 w-48 animate-pulse rounded-xl bg-surface-warm" />
        <div className="h-56 animate-pulse rounded-3xl bg-surface-warm" />
        <div className="h-28 animate-pulse rounded-2xl bg-surface-warm" />
      </div>
    );
  }

  if (error || !mess) {
    return (
      <div className="mx-auto max-w-xl px-4 pt-16 text-center">
        <h1 className="text-2xl font-bold text-ink">
          {error ? "Unable to load menu" : "Menu not found"}
        </h1>
        {error && <p className="mt-2 text-sm text-ink-muted">{error}</p>}
        <Link
          href="/search"
          className="mt-5 inline-flex rounded-full bg-terracotta px-5 py-2.5 text-sm font-bold text-white"
        >
          Back to discovery
        </Link>
      </div>
    );
  }

  const activeDay =
    mess.weeklyMenu.find((d) => d.dayKey === selectedDayKey) ?? mess.weeklyMenu[0];
  const hasDiscount = mess.pricing.discountAmount > 0;

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pb-28 pt-4 sm:px-6">
      {/* Header */}
      <header className="flex items-center gap-3 py-2">
        <Link
          href={`/messes/${mess.id}`}
          aria-label={`Back to ${mess.name}`}
          className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border bg-surface text-ink shadow-warm-sm hover:border-border-strong"
        >
          <ArrowLeft size={19} weight="bold" aria-hidden="true" />
        </Link>
        <div className="min-w-0">
          <h1 className="truncate text-[20px] font-bold tracking-tight text-ink sm:text-2xl">
            Today&apos;s Menu
          </h1>
          <p className="truncate text-xs text-ink-muted">{mess.name}</p>
        </div>
      </header>

      {activeDay ? (
        <>
          {/* Day Selector Tabs */}
          <div
            role="tablist"
            aria-label="Weekly menu days"
            className="no-scrollbar mt-3 flex gap-2 overflow-x-auto pb-1"
          >
            {mess.weeklyMenu.map((day) => {
              const isSelected = day.dayKey === activeDay.dayKey;
              return (
                <button
                  key={day.dayKey}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setSelectedDayKey(day.dayKey)}
                  className={`shrink-0 rounded-2xl border px-4 py-2 text-center transition-colors ${
                    isSelected
                      ? "border-terracotta-border bg-terracotta-soft text-ink-display"
                      : "border-transparent bg-transparent text-ink-muted hover:bg-surface-warm hover:text-ink"
                  }`}
                >
                  <p
                    className={`text-sm font-bold ${
                      isSelected ? "text-terracotta" : "text-ink"
                    }`}
                  >
                    {day.dayShort}
                  </p>
                  <p className="text-[11px] font-medium tabular-nums">
                    {day.dateLabel}
                  </p>
                </button>
              );
            })}
          </div>

          {/* Hero Thali Photo */}
          <div className="mt-4 overflow-hidden rounded-3xl border border-border bg-surface-warm shadow-warm-sm">
            <img
              src={mess.menuImage}
              alt={`${mess.name} ${activeDay.dayShort} thali`}
              className="aspect-[16/10] w-full object-cover"
            />
          </div>

          {/* Meal Heading + Badge */}
          <div className="mt-5 flex items-center justify-between gap-3">
            <div>
              <h2 className="text-[22px] font-bold tracking-tight text-ink">
                {activeDay.dayShort}&apos;s Menu
              </h2>
              <p className="text-xs font-medium text-ink-muted tabular-nums">
                {mess.verifiedItemCount} verified items in {mess.signatureThaliName}
              </p>
            </div>

            <span
              className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold capitalize ${
                activeDay.dietary === "non-veg"
                  ? "bg-terracotta-soft text-terracotta"
                  : "bg-veg-soft text-veg"
              }`}
            >
              <Leaf size={13} weight="fill" aria-hidden="true" />
              {activeDay.dietary}
            </span>
          </div>

          {/* Lunch & Dinner Rows */}
          <div className="mt-4 space-y-3">
            {[activeDay.lunch, activeDay.dinner].map((slot) => (
              <div
                key={slot.label}
                className="flex items-start gap-3.5 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm"
              >
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-terracotta-soft text-terracotta">
                  <BowlFood size={24} weight="duotone" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <h3 className="text-[15px] font-bold text-ink">
                    {slot.label}{" "}
                    <span className="font-medium text-ink-muted tabular-nums">
                      ({slot.timeWindow})
                    </span>
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-ink">
                    {slot.items.length > 0 ? slot.items.join(", ") : "Not scheduled"}
                  </p>
                  {slot.quantityNote && (
                    <p className="mt-1 text-xs text-ink-muted">{slot.quantityNote}</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
          No weekly menu entries published yet for {mess.name}.
        </div>
      )}

      {/* Sticky Price & Join CTA */}
      <div className="fixed inset-x-0 bottom-[74px] z-30 border-t border-border bg-surface/95 px-4 py-3 backdrop-blur-md md:bottom-0">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4">
          <div className="tabular-nums">
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-ink">
                {formatCurrency(mess.pricing.finalPrice)}
              </span>
              {hasDiscount && (
                <span className="text-xs font-medium text-ink-subtle line-through">
                  {formatCurrency(mess.pricing.originalPrice)}
                </span>
              )}
              <span className="text-sm font-medium text-ink-muted">per meal</span>
            </div>
            {hasDiscount && mess.pricing.appliedCoupon && (
              <p className="text-[11px] font-semibold text-terracotta">
                Includes {mess.pricing.appliedCoupon.code} (−
                {formatCurrency(mess.pricing.discountAmount)})
              </p>
            )}
          </div>

          <button
            type="button"
            onClick={() => setJoinOpen(true)}
            className="rounded-2xl bg-terracotta px-7 py-3 text-sm font-bold text-white shadow-cta transition-colors hover:bg-terracotta-dark"
          >
            Join Mess
          </button>
        </div>
      </div>

      {/* Join Mess Preview Dialog */}
      {joinOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Join ${mess.name}`}
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 backdrop-blur-[2px]"
        >
          <div className="w-full max-w-sm rounded-3xl border border-border bg-surface p-6 text-center shadow-warm-md">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-veg-soft text-veg">
              <CheckCircle size={28} weight="fill" aria-hidden="true" />
            </div>
            <h2 className="mt-3 text-lg font-bold text-ink">
              Order &amp; Subscription Flow
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-ink-muted">
              Server-validated orders, coupon redemptions, weekly/monthly
              subscriptions, and QR visit verification for{" "}
              <span className="font-semibold text-ink">{mess.name}</span> are
              tracked in GitHub issue{" "}
              <span className="font-mono font-semibold text-terracotta">#4</span>.
            </p>
            <button
              type="button"
              onClick={() => setJoinOpen(false)}
              className="mt-5 inline-flex w-full items-center justify-center gap-1.5 rounded-full bg-terracotta py-2.5 text-sm font-bold text-white hover:bg-terracotta-dark"
            >
              <X size={15} weight="bold" aria-hidden="true" />
              Got it
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
