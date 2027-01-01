"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  BowlFood,
  Leaf,
  NavigationArrow,
  UserCircle,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { DesktopNav } from "@/components/Navigation";
import { useNearBite } from "@/components/NearBiteProvider";
import { OrderSubscribeSheet } from "@/components/OrderSubscribeSheet";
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
      <div className="mx-auto w-full max-w-3xl space-y-4 px-4 pt-6">
        <div className="h-10 w-48 animate-pulse rounded-xl bg-surface-muted" />
        <div className="h-56 animate-pulse rounded-2xl bg-surface-muted" />
        <div className="h-28 animate-pulse rounded-2xl bg-surface-muted" />
      </div>
    );
  }

  if (error || !mess) {
    return (
      <div className="mx-auto max-w-xl px-4 pt-16 text-center">
        <h1 className="text-2xl font-extrabold text-ink">
          {error ? "Unable to load menu" : "Menu not found"}
        </h1>
        {error && <p className="mt-2 text-sm text-ink-muted">{error}</p>}
        <Link
          href="/search"
          className="mt-5 inline-flex min-h-[44px] items-center rounded-xl bg-brand px-5 text-sm font-bold text-white hover:bg-brand-dark"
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
    <div className="min-h-[100dvh] bg-canvas pb-28">
      {/* Sticky Header */}
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-2 px-4 py-2 sm:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <Link
              href={`/messes/${mess.id}`}
              aria-label={`Back to ${mess.name}`}
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-border bg-surface text-ink hover:bg-surface-muted"
            >
              <ArrowLeft size={19} weight="bold" aria-hidden="true" />
            </Link>
            <div className="min-w-0">
              <h1 className="truncate text-[17px] font-extrabold tracking-tight text-ink sm:text-[20px]">
                Weekly Menu
              </h1>
              <p className="truncate text-[11px] font-medium text-ink-muted">{mess.name}</p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <DesktopNav />
            <Link
              href="/account"
              aria-label="Account and team portals"
              className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-border bg-surface text-ink hover:bg-surface-muted md:hidden"
            >
              <UserCircle size={22} weight="regular" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-3xl px-4 pt-4 sm:px-6">
        {activeDay ? (
          <>
            {/* Day Selector Tabs */}
            <div
              role="tablist"
              aria-label="Weekly menu days"
              className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0"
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
                    className={`min-h-[50px] shrink-0 rounded-xl border px-3.5 py-1.5 text-center transition-colors ${
                      isSelected
                        ? "border-brand-border bg-brand-soft text-brand"
                        : "border-border bg-surface-subtle text-ink-muted hover:text-ink"
                    }`}
                  >
                    <p className={`text-xs font-extrabold ${isSelected ? "text-brand" : "text-ink"}`}>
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
            <div className="mt-4 overflow-hidden rounded-2xl border border-border bg-surface-muted">
              <img
                src={mess.menuImage}
                alt={`${mess.name} ${activeDay.dayShort} thali`}
                className="aspect-[16/10] w-full object-cover"
              />
            </div>

            {/* Meal Heading + Dietary Badge */}
            <div className="mt-4 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h2 className="truncate text-[20px] font-extrabold tracking-tight text-ink">
                  {activeDay.dayShort}&apos;s Thali Menu
                </h2>
                <p className="text-xs font-medium text-ink-muted tabular-nums">
                  {mess.verifiedItemCount} verified Menu Items in {mess.signatureThaliName}
                </p>
              </div>

              <span
                className={`inline-flex shrink-0 items-center gap-1 rounded-md px-2.5 py-1 text-xs font-bold capitalize ${
                  activeDay.dietary === "non-veg"
                    ? "bg-brand-soft text-brand"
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
                  className="flex items-start gap-3 rounded-2xl border border-border bg-surface p-4"
                >
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand">
                    <BowlFood size={22} weight="fill" aria-hidden="true" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h3 className="text-[15px] font-extrabold text-ink">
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
          <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface-subtle p-8 text-center text-sm text-ink-muted">
            No weekly menu entries published yet for {mess.name}.
          </div>
        )}
      </main>

      {/* Sticky Price & Discovery Bar (safely above BottomNav on mobile) */}
      <div
        data-sticky-bar="menu"
        className="fixed inset-x-0 bottom-[var(--bottom-nav-offset)] z-30 border-t border-border bg-surface/98 px-4 py-2.5 shadow-bar backdrop-blur-md md:bottom-0 md:pb-[max(0.75rem,env(safe-area-inset-bottom))]"
      >
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3">
          <div className="min-w-0 tabular-nums">
            <div className="flex flex-wrap items-baseline gap-1.5">
              <span className="text-[20px] font-extrabold text-ink">
                {formatCurrency(mess.pricing.finalPrice)}
              </span>
              {hasDiscount && (
                <span className="text-xs font-medium text-ink-subtle line-through">
                  {formatCurrency(mess.pricing.originalPrice)}
                </span>
              )}
              <span className="text-xs font-medium text-ink-muted">/ meal</span>
            </div>
            {hasDiscount && mess.pricing.appliedCoupon && (
              <p className="truncate text-[11px] font-bold text-brand">
                <span className="font-mono">{mess.pricing.appliedCoupon.code}</span> (−
                {formatCurrency(mess.pricing.discountAmount)})
              </p>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <a
              href={`https://www.google.com/maps/search/?api=1&query=${mess.coordinates.lat},${mess.coordinates.lng}`}
              target="_blank"
              rel="noreferrer"
              aria-label="Directions to mess"
              className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-border bg-surface text-brand hover:bg-surface-muted"
            >
              <NavigationArrow size={18} weight="fill" aria-hidden="true" />
            </a>
            <button
              type="button"
              onClick={() => setJoinOpen(true)}
              className="min-h-[44px] rounded-xl bg-brand px-4 text-xs font-bold text-white transition-colors hover:bg-brand-dark sm:px-5 sm:text-sm"
            >
              Join Mess
            </button>
          </div>
        </div>
      </div>

      {/* Order & Subscription Sheet */}
      <OrderSubscribeSheet
        mess={mess}
        open={joinOpen}
        onClose={() => setJoinOpen(false)}
      />
    </div>
  );
}
