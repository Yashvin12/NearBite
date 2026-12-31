"use client";

import Link from "next/link";
import { Heart, MapPin, Scales, Star, Tag } from "@phosphor-icons/react";
import { useNearBite } from "@/components/NearBiteProvider";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

interface MessCardProps {
  mess: RankedMess;
  isCompared?: boolean;
  onToggleCompare?: (id: string) => void;
}

export function MessCard({ mess, isCompared = false, onToggleCompare }: MessCardProps) {
  const { isSaved, toggleSaved } = useNearBite();
  const saved = isSaved(mess.id);
  const hasDiscount = mess.pricing.discountAmount > 0 && mess.pricing.appliedCoupon !== null;

  return (
    <article className="group relative flex gap-3.5 rounded-2xl border border-border bg-surface p-3 shadow-warm-sm transition-all hover:border-border-strong hover:shadow-warm-md">
      <Link
        href={`/messes/${mess.id}`}
        className="relative h-24 w-24 shrink-0 overflow-hidden rounded-xl bg-surface-warm sm:h-28 sm:w-28"
      >
        <img
          src={mess.thumbnail}
          alt={mess.name}
          className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
        />
      </Link>

      <div className="flex min-w-0 flex-1 flex-col justify-between">
        <div>
          <div className="flex items-start justify-between gap-2">
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                mess.isOpen
                  ? "bg-veg-soft text-veg"
                  : "bg-surface-warm text-ink-muted"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  mess.isOpen ? "bg-veg" : "bg-ink-subtle"
                }`}
              />
              {mess.isOpen ? "Open" : "Closed"}
            </span>
            <div className="flex items-center gap-1">
              {onToggleCompare && (
                <button
                  type="button"
                  onClick={() => onToggleCompare(mess.id)}
                  aria-label={isCompared ? `Remove ${mess.name} from compare` : `Compare ${mess.name}`}
                  aria-pressed={isCompared}
                  className={`inline-flex h-8 items-center gap-1 rounded-full px-2 text-[11px] font-semibold transition-colors ${
                    isCompared
                      ? "bg-terracotta text-white"
                      : "border border-border bg-canvas text-ink-muted hover:border-terracotta-border hover:text-terracotta"
                  }`}
                >
                  <Scales size={13} weight={isCompared ? "fill" : "regular"} aria-hidden="true" />
                  <span className="hidden sm:inline">{isCompared ? "Added" : "Compare"}</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => toggleSaved(mess.id)}
                aria-label={saved ? `Remove ${mess.name} from saved` : `Save ${mess.name}`}
                aria-pressed={saved}
                className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full transition-colors ${
                  saved
                    ? "bg-terracotta-soft text-terracotta"
                    : "text-ink-muted hover:bg-surface-warm hover:text-terracotta"
                }`}
              >
                <Heart size={18} weight={saved ? "fill" : "regular"} aria-hidden="true" />
              </button>
            </div>
          </div>

          <Link href={`/messes/${mess.id}`} className="mt-0.5 block">
            <h3 className="truncate text-[16px] font-bold tracking-tight text-ink">
              {mess.name}
            </h3>
          </Link>

          <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-xs text-ink-muted tabular-nums">
            <span className="inline-flex items-center gap-1 font-medium text-ink">
              <Star size={13} weight="fill" className="text-amber" aria-hidden="true" />
              {mess.ratings.overall.toFixed(1)}
              <span className="font-normal text-ink-muted">
                ({mess.ratings.reviewCount})
              </span>
            </span>
            <span className="inline-flex items-center gap-0.5">
              <MapPin size={13} weight="fill" className="text-terracotta/80" aria-hidden="true" />
              {formatDistance(mess.distanceMeters)}
            </span>
            <span className="hidden sm:inline text-ink-subtle">•</span>
            <span className="hidden sm:inline font-medium text-ink-muted">
              {mess.verifiedItemCount} items
            </span>
          </div>
        </div>

        <div className="mt-2 flex items-end justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate text-xs text-ink-muted">
              {mess.tags.join(" · ")}
            </p>
            {hasDiscount && mess.pricing.appliedCoupon && (
              <p className="mt-1 inline-flex items-center gap-1 rounded-md bg-terracotta-soft px-1.5 py-0.5 text-[10px] font-bold text-terracotta">
                <Tag size={11} weight="fill" aria-hidden="true" />
                <span className="font-mono">{mess.pricing.appliedCoupon.code}</span>
                <span>−{formatCurrency(mess.pricing.discountAmount)}</span>
              </p>
            )}
          </div>

          <div className="shrink-0 text-right tabular-nums">
            {hasDiscount && (
              <p className="text-[11px] font-medium text-ink-subtle line-through">
                {formatCurrency(mess.pricing.originalPrice)}
              </p>
            )}
            <p className="text-[18px] font-extrabold leading-none text-ink">
              {formatCurrency(mess.pricing.finalPrice)}
            </p>
            <p className="mt-0.5 text-[10px] font-medium text-ink-muted">
              per meal
            </p>
          </div>
        </div>
      </div>
    </article>
  );
}
