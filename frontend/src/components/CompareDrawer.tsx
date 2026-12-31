"use client";

import Link from "next/link";
import { CheckCircle, MapPin, Star, Tag, WarningCircle, X } from "@phosphor-icons/react";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

interface CompareDrawerProps {
  open: boolean;
  onClose: () => void;
  messes: RankedMess[];
  onRemove: (id: string) => void;
  onClear: () => void;
  loading?: boolean;
  error?: string | null;
}

export function CompareDrawer({
  open,
  onClose,
  messes,
  onRemove,
  onClear,
  loading = false,
  error = null,
}: CompareDrawerProps) {
  if (!open) return null;

  const lowestFinalPrice =
    messes.length > 0 ? Math.min(...messes.map((m) => m.pricing.finalPrice)) : null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Coupon-aware mess comparison"
      className="fixed inset-0 z-50 flex items-end justify-center bg-ink/45 backdrop-blur-[2px] md:items-center md:p-6"
    >
      <div className="flex max-h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-t-3xl border border-border bg-canvas shadow-warm-md md:rounded-3xl">
        <div className="flex items-center justify-between gap-3 border-b border-border bg-surface px-5 py-4">
          <div>
            <h2 className="text-lg font-bold text-ink">
              Coupon-Aware Comparison
            </h2>
            <p className="text-xs text-ink-muted">
              Side-by-side Effective Price, verified items, ratings, and coupon rules
            </p>
          </div>
          <div className="flex items-center gap-2">
            {messes.length > 0 && (
              <button
                type="button"
                onClick={onClear}
                className="rounded-full border border-border px-3 py-1.5 text-xs font-semibold text-ink-muted hover:bg-surface-warm hover:text-ink"
              >
                Clear all
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close comparison"
              className="flex h-9 w-9 items-center justify-center rounded-full bg-surface-warm text-ink hover:bg-border"
            >
              <X size={18} weight="bold" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div className="overflow-y-auto p-4 sm:p-5">
          {loading ? (
            <div className="grid gap-3 sm:grid-cols-2">
              {[1, 2].map((idx) => (
                <div key={idx} className="h-64 animate-pulse rounded-2xl bg-surface-warm" />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-2xl border border-terracotta-border bg-terracotta-soft p-4 text-sm text-ink-display">
              {error}
            </div>
          ) : messes.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-8 text-center text-sm text-ink-muted">
              Select two or more messes to compare Effective Prices side by side.
            </div>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {messes.map((mess) => {
                const isWinner =
                  lowestFinalPrice !== null && mess.pricing.finalPrice === lowestFinalPrice;
                const hasDiscount =
                  mess.pricing.discountAmount > 0 && mess.pricing.appliedCoupon !== null;

                return (
                  <article
                    key={mess.id}
                    className={`flex flex-col rounded-2xl border bg-surface p-4 shadow-warm-sm ${
                      isWinner ? "border-terracotta ring-1 ring-terracotta/40" : "border-border"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        {isWinner && (
                          <span className="mb-1 inline-flex items-center gap-1 rounded-full bg-veg-soft px-2 py-0.5 text-[10px] font-bold text-veg">
                            <CheckCircle size={12} weight="fill" aria-hidden="true" />
                            Lowest Effective Price
                          </span>
                        )}
                        <h3 className="truncate text-base font-bold text-ink">{mess.name}</h3>
                        <p className="text-xs text-ink-muted">{mess.signatureThaliName}</p>
                      </div>
                      <button
                        type="button"
                        onClick={() => onRemove(mess.id)}
                        aria-label={`Remove ${mess.name} from comparison`}
                        className="rounded-full p-1 text-ink-muted hover:bg-surface-warm hover:text-ink"
                      >
                        <X size={14} weight="bold" aria-hidden="true" />
                      </button>
                    </div>

                    <div className="mt-3 rounded-xl bg-surface-warm p-3 tabular-nums">
                      <div className="flex items-baseline justify-between text-xs text-ink-muted">
                        <span>Original Price</span>
                        <span className={hasDiscount ? "line-through" : "font-semibold text-ink"}>
                          {formatCurrency(mess.pricing.originalPrice)}
                        </span>
                      </div>
                      <div className="mt-1 flex items-baseline justify-between text-xs text-terracotta">
                        <span>Coupon Discount</span>
                        <span className="font-bold">
                          {hasDiscount ? `−${formatCurrency(mess.pricing.discountAmount)}` : formatCurrency(0)}
                        </span>
                      </div>
                      <div className="mt-2 flex items-baseline justify-between border-t border-border pt-2">
                        <span className="text-xs font-bold text-ink">Effective Price</span>
                        <span className="text-xl font-extrabold text-ink">
                          {formatCurrency(mess.pricing.finalPrice)}
                        </span>
                      </div>
                    </div>

                    {mess.pricing.appliedCoupon && (
                      <div className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-terracotta-soft px-2.5 py-1.5 text-[11px] font-semibold text-ink-display">
                        <Tag size={13} weight="fill" className="text-terracotta" aria-hidden="true" />
                        <span className="font-mono font-bold text-terracotta">
                          {mess.pricing.appliedCoupon.code}
                        </span>
                        <span className="truncate">{mess.pricing.appliedCoupon.title}</span>
                      </div>
                    )}

                    {mess.pricing.rejectedCoupons.map((rc) => (
                      <div
                        key={rc.code}
                        className="mt-1.5 flex items-center justify-between gap-2 rounded-lg bg-canvas px-2.5 py-1 text-[11px] text-ink-muted"
                      >
                        <span className="inline-flex items-center gap-1 font-mono font-semibold">
                          <WarningCircle size={12} aria-hidden="true" />
                          {rc.code}
                        </span>
                        <span className="truncate">{rc.reason}</span>
                      </div>
                    ))}

                    <dl className="mt-3 space-y-1.5 border-t border-border pt-3 text-xs tabular-nums">
                      <div className="flex justify-between">
                        <dt className="text-ink-muted">Verified items</dt>
                        <dd className="font-bold text-ink">{mess.verifiedItemCount} items</dd>
                      </div>
                      <div className="flex justify-between">
                        <dt className="text-ink-muted">Distance</dt>
                        <dd className="inline-flex items-center gap-1 font-semibold text-ink">
                          <MapPin size={12} weight="fill" className="text-terracotta" aria-hidden="true" />
                          {formatDistance(mess.distanceMeters)}
                        </dd>
                      </div>
                      <div className="flex justify-between">
                        <dt className="text-ink-muted">Rating</dt>
                        <dd className="inline-flex items-center gap-1 font-semibold text-ink">
                          <Star size={12} weight="fill" className="text-amber" aria-hidden="true" />
                          {mess.ratings.overall.toFixed(1)} ({mess.ratings.reviewCount})
                        </dd>
                      </div>
                      <div className="flex justify-between">
                        <dt className="text-ink-muted">Taste / Hygiene</dt>
                        <dd className="font-semibold text-ink">
                          {mess.ratings.taste.toFixed(1)} / {mess.ratings.hygiene.toFixed(1)}
                        </dd>
                      </div>
                      <div className="flex justify-between">
                        <dt className="text-ink-muted">Quantity / Afford.</dt>
                        <dd className="font-semibold text-ink">
                          {mess.ratings.quantity.toFixed(1)} / {mess.ratings.affordability.toFixed(1)}
                        </dd>
                      </div>
                    </dl>

                    <div className="mt-4 flex gap-2">
                      <Link
                        href={`/messes/${mess.id}`}
                        className="flex-1 rounded-full border border-border py-2 text-center text-xs font-semibold text-ink hover:bg-surface-warm"
                      >
                        Details
                      </Link>
                      <Link
                        href={`/messes/${mess.id}/menu`}
                        className="flex-1 rounded-full bg-terracotta py-2 text-center text-xs font-bold text-white hover:bg-terracotta-dark"
                      >
                        Menu
                      </Link>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
