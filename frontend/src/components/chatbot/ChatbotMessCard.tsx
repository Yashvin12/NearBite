"use client";

import Link from "next/link";
import { CaretRight, MapPin, Star, Tag } from "@phosphor-icons/react";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { ChatbotSuggestedMess } from "@/types/chatbot";

interface ChatbotMessCardProps {
  mess: ChatbotSuggestedMess;
  onNavigate?: () => void;
}

function formatPrice(amount: number): string {
  return formatCurrency(Number.isInteger(amount) ? amount : Number(amount.toFixed(2)));
}

function normalizeDietary(dietary?: string | null): {
  label: string;
  borderClass: string;
  dotClass: string;
} | null {
  if (!dietary) return null;
  const lowered = dietary.toLowerCase().replaceAll("_", "-").trim();
  if (lowered === "non-veg" || lowered === "non veg" || lowered === "non-vegetarian") {
    return { label: "Non-Veg", borderClass: "border-brand", dotClass: "bg-brand" };
  }
  if (lowered === "jain") {
    return { label: "Jain", borderClass: "border-amber", dotClass: "bg-amber" };
  }
  if (lowered === "veg" || lowered === "vegetarian" || lowered === "pure veg") {
    return { label: "Pure Veg", borderClass: "border-veg", dotClass: "bg-veg" };
  }
  return { label: dietary, borderClass: "border-border-strong", dotClass: "bg-ink-muted" };
}

export function ChatbotMessCard({ mess, onNavigate }: ChatbotMessCardProps) {
  const target = mess.slug?.trim() || (mess.id != null ? String(mess.id) : null);
  const href = target ? `/messes/${encodeURIComponent(target)}` : null;

  const hasEffectivePrice =
    typeof mess.effective_price === "number" && Number.isFinite(mess.effective_price);
  const hasOriginalPrice =
    typeof mess.original_price === "number" && Number.isFinite(mess.original_price);
  const showStruckOriginal =
    hasEffectivePrice &&
    hasOriginalPrice &&
    (mess.original_price as number) > (mess.effective_price as number);
  const hasRating = typeof mess.rating === "number" && Number.isFinite(mess.rating);
  const hasDistance =
    typeof mess.distance_km === "number" && Number.isFinite(mess.distance_km);
  const hasOpenStatus = typeof mess.is_open === "boolean";
  const dietaryInfo = normalizeDietary(mess.dietary);
  const couponCode = mess.applied_coupon?.code?.trim() || null;

  const content = (
    <div className="flex flex-col gap-2">
      {/* Row 1: Mess name + solid green rating pill */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h4 className="truncate text-[14px] font-extrabold leading-snug text-ink group-hover:text-brand">
            {mess.name}
          </h4>
          {(mess.signature_thali_name || dietaryInfo || mess.locality || (typeof mess.verified_item_count === "number" && mess.verified_item_count > 0)) && (
            <div className="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[11px] font-medium text-ink-muted">
              {dietaryInfo && (
                <span className="inline-flex items-center gap-1">
                  <span
                    aria-hidden="true"
                    className={`inline-flex h-3 w-3 shrink-0 items-center justify-center rounded-[2px] border ${dietaryInfo.borderClass}`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${dietaryInfo.dotClass}`} />
                  </span>
                  <span>{dietaryInfo.label}</span>
                </span>
              )}
              {(mess.signature_thali_name || mess.locality) && (
                <>
                  {dietaryInfo && (
                    <span aria-hidden="true" className="text-ink-subtle">
                      ·
                    </span>
                  )}
                  <span className="truncate">
                    {mess.signature_thali_name || mess.locality}
                  </span>
                </>
              )}
              {typeof mess.verified_item_count === "number" && mess.verified_item_count > 0 && (
                <>
                  {(dietaryInfo || mess.signature_thali_name || mess.locality) && (
                    <span aria-hidden="true" className="text-ink-subtle">
                      ·
                    </span>
                  )}
                  <span className="tabular-nums">{mess.verified_item_count} items</span>
                </>
              )}
            </div>
          )}
        </div>

        {hasRating && (
          <span className="inline-flex shrink-0 items-center gap-0.5 rounded-md bg-veg px-1.5 py-0.5 text-[11px] font-bold text-white tabular-nums">
            <span>{(mess.rating as number).toFixed(1)}</span>
            <Star size={10} weight="fill" aria-hidden="true" />
          </span>
        )}
      </div>

      {/* Row 2: Applied Coupon badge */}
      {couponCode && (
        <div className="flex items-center gap-1.5">
          <span className="inline-flex max-w-full items-center gap-1 rounded-md border border-dashed border-brand-border bg-brand-soft px-2 py-0.5 text-[11px] font-bold text-brand">
            <Tag size={12} weight="fill" className="shrink-0" aria-hidden="true" />
            <span className="truncate font-mono tracking-tight">{couponCode}</span>
          </span>
          {mess.applied_coupon?.title && (
            <span className="truncate text-[11px] font-medium text-ink-muted">
              {mess.applied_coupon.title}
            </span>
          )}
        </div>
      )}

      {/* Row 3: Distance / Open status vs Effective / Original Price */}
      <div className="flex items-center justify-between gap-2 border-t border-border pt-2">
        <div className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[11px] tabular-nums">
          {hasDistance && (
            <span className="inline-flex items-center gap-1 font-semibold text-ink">
              <MapPin size={12} weight="fill" className="shrink-0 text-ink-muted" aria-hidden="true" />
              {formatDistance(Math.round((mess.distance_km as number) * 1000))}
            </span>
          )}
          {hasDistance && hasOpenStatus && (
            <span aria-hidden="true" className="text-ink-subtle">
              ·
            </span>
          )}
          {hasOpenStatus && (
            <span className={`font-semibold ${mess.is_open ? "text-veg" : "text-ink-muted"}`}>
              {mess.is_open ? "Open" : "Closed"}
            </span>
          )}
          {!hasDistance && !hasOpenStatus && mess.locality && (
            <span className="truncate font-medium text-ink-muted">{mess.locality}</span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5 tabular-nums">
          {hasEffectivePrice && (
            <div className="flex items-baseline gap-1 text-right">
              {showStruckOriginal && (
                <span className="text-[11px] font-medium text-ink-subtle line-through">
                  {formatPrice(mess.original_price as number)}
                </span>
              )}
              <span className="text-[15px] font-extrabold text-ink">
                {formatPrice(mess.effective_price as number)}
              </span>
            </div>
          )}
          {!hasEffectivePrice && hasOriginalPrice && (
            <span className="text-[15px] font-extrabold text-ink">
              {formatPrice(mess.original_price as number)}
            </span>
          )}
          {href && (
            <CaretRight
              size={14}
              weight="bold"
              className="shrink-0 text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-brand"
              aria-hidden="true"
            />
          )}
        </div>
      </div>
    </div>
  );

  if (href) {
    return (
      <Link
        href={href}
        onClick={onNavigate}
        className="group block min-h-[44px] rounded-xl border border-border bg-surface p-3 shadow-warm-sm transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand"
      >
        {content}
      </Link>
    );
  }

  return (
    <article className="rounded-xl border border-border bg-surface p-3 shadow-warm-sm">
      {content}
    </article>
  );
}
