"use client";

import Link from "next/link";
import { Heart, MapPin, Scales, Star, Tag } from "@phosphor-icons/react";
import { useNearBite } from "@/components/NearBiteProvider";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

function dietaryLabel(dietary: RankedMess["dietary"]): string {
  switch (dietary) {
    case "veg":
      return "Pure Veg";
    case "jain":
      return "Jain";
    case "non-veg":
      return "Non-Veg";
  }
}

function DietaryDot({ dietary }: { dietary: RankedMess["dietary"] }) {
  const colorClass =
    dietary === "non-veg"
      ? "border-brand text-brand"
      : dietary === "jain"
        ? "border-amber text-amber"
        : "border-veg text-veg";
  const dotClass =
    dietary === "non-veg"
      ? "bg-brand"
      : dietary === "jain"
        ? "bg-amber"
        : "bg-veg";

  return (
    <span
      aria-hidden="true"
      className={`inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[3px] border ${colorClass}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dotClass}`} />
    </span>
  );
}

interface DiscoveryMessCardProps {
  mess: RankedMess;
  isCompared?: boolean;
  onToggleCompare?: (id: string) => void;
}

export function PopularMessCard({
  mess,
  isCompared = false,
  onToggleCompare,
}: DiscoveryMessCardProps) {
  const { isSaved, toggleSaved } = useNearBite();
  const saved = isSaved(mess.id);
  const hasDiscount =
    mess.pricing.discountAmount > 0 && mess.pricing.appliedCoupon !== null;

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-border bg-surface transition-colors hover:border-border-strong">
      {/* Photo header with scrim coupon badge & Save button */}
      <div className="relative aspect-[16/10] w-full overflow-hidden bg-surface-muted">
        <Link
          href={`/messes/${mess.id}`}
          aria-label={`View ${mess.name}`}
          className="block h-full w-full"
        >
          <img
            src={mess.thumbnail}
            alt={mess.name}
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-black/75 via-black/30 to-transparent"
          />
        </Link>

        {/* Top-right Save control (>= 44x44px tap target) */}
        <button
          type="button"
          onClick={() => toggleSaved(mess.id)}
          aria-label={saved ? `Remove ${mess.name} from saved` : `Save ${mess.name}`}
          aria-pressed={saved}
          className={`absolute right-2 top-2 flex h-11 w-11 items-center justify-center rounded-full backdrop-blur-sm transition-colors ${
            saved
              ? "bg-white text-brand"
              : "bg-black/40 text-white hover:bg-black/55"
          }`}
        >
          <Heart size={20} weight={saved ? "fill" : "bold"} aria-hidden="true" />
        </button>

        {/* Bottom-left Coupon scrim overlay */}
        {hasDiscount && mess.pricing.appliedCoupon && (
          <div className="pointer-events-none absolute bottom-2.5 left-3 right-3 flex items-center gap-1.5 text-white">
            <Tag size={14} weight="fill" className="shrink-0 text-white" aria-hidden="true" />
            <p className="truncate text-[13px] font-extrabold tracking-tight uppercase tabular-nums">
              FLAT {formatCurrency(mess.pricing.discountAmount)} OFF
              <span className="ml-1.5 rounded bg-white/20 px-1.5 py-0.5 font-mono text-[10px] font-bold tracking-normal">
                {mess.pricing.appliedCoupon.code}
              </span>
            </p>
          </div>
        )}
      </div>

      {/* Structured 3-row metadata */}
      <div className="flex flex-1 flex-col justify-between p-3.5">
        <div>
          {/* Row 1: Mess name + solid green rating pill */}
          <div className="flex items-start justify-between gap-2">
            <Link href={`/messes/${mess.id}`} className="min-w-0 flex-1">
              <h3 className="truncate text-[16px] font-extrabold leading-snug text-ink group-hover:text-brand">
                {mess.name}
              </h3>
            </Link>
            <span
              className="inline-flex shrink-0 items-center gap-0.5 rounded-md bg-veg px-1.5 py-0.5 text-[12px] font-bold text-white tabular-nums"
              title={`${mess.ratings.reviewCount} verified reviews`}
            >
              <span>{mess.ratings.overall.toFixed(1)}</span>
              <Star size={11} weight="fill" aria-hidden="true" />
            </span>
          </div>

          {/* Row 2: Dietary Preference + verified Menu Item count */}
          <div className="mt-1 flex items-center gap-1.5 text-[12px] font-medium text-ink-muted">
            <DietaryDot dietary={mess.dietary} />
            <span className="truncate">
              {dietaryLabel(mess.dietary)}
              {mess.verifiedItemCount > 0 && (
                <span className="tabular-nums"> · {mess.verifiedItemCount} verified items</span>
              )}
            </span>
          </div>
        </div>

        {/* Row 3: Hairline footer — Distance/Open vs Effective/Original Price */}
        <div className="mt-3 flex items-center justify-between gap-2 border-t border-border pt-2.5">
          <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 text-[12px] tabular-nums">
            <span className="inline-flex items-center gap-1 font-semibold text-ink">
              <MapPin size={13} weight="fill" className="shrink-0 text-ink-muted" aria-hidden="true" />
              {formatDistance(mess.distanceMeters)}
            </span>
            <span className="text-ink-subtle" aria-hidden="true">·</span>
            <span className={`font-semibold ${mess.isOpen ? "text-veg" : "text-ink-muted"}`}>
              {mess.isOpen ? "Open" : "Closed"}
            </span>
          </div>

          <div className="flex shrink-0 items-baseline gap-1.5 text-right tabular-nums">
            {hasDiscount && (
              <span className="text-[12px] font-medium text-ink-subtle line-through">
                {formatCurrency(mess.pricing.originalPrice)}
              </span>
            )}
            <span className="text-[16px] font-extrabold text-ink">
              {formatCurrency(mess.pricing.finalPrice)}
            </span>
            <span className="text-[11px] font-medium text-ink-muted">/ meal</span>
          </div>
        </div>

        {onToggleCompare && (
          <div className="mt-2.5 border-t border-border pt-2">
            <button
              type="button"
              onClick={() => onToggleCompare(mess.id)}
              aria-label={isCompared ? `Remove ${mess.name} from compare` : `Compare ${mess.name}`}
              aria-pressed={isCompared}
              className={`inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-xl border text-[12px] font-bold transition-colors ${
                isCompared
                  ? "border-brand bg-brand text-white"
                  : "border-border bg-surface-subtle text-ink hover:border-brand-border hover:bg-brand-soft hover:text-brand"
              }`}
            >
              <Scales size={15} weight={isCompared ? "fill" : "bold"} aria-hidden="true" />
              <span>{isCompared ? "Added to compare" : "Compare Effective Price"}</span>
            </button>
          </div>
        )}
      </div>
    </article>
  );
}
