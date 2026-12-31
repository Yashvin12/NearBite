"use client";

import Link from "next/link";
import { MapPin, Tag } from "@phosphor-icons/react";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

export function PopularMessCard({ mess }: { mess: RankedMess }) {
  const hasDiscount = mess.pricing.discountAmount > 0;

  return (
    <Link
      href={`/messes/${mess.id}`}
      className="group flex flex-col overflow-hidden rounded-2xl border border-border bg-surface p-2 shadow-warm-sm transition-all hover:border-border-strong hover:shadow-warm-md"
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden rounded-xl bg-surface-warm">
        <img
          src={mess.thumbnail}
          alt={mess.name}
          className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
        />
        {hasDiscount && (
          <span className="absolute left-2 top-2 inline-flex items-center gap-0.5 rounded-full bg-terracotta px-2 py-0.5 text-[10px] font-bold text-white shadow-warm-sm tabular-nums">
            <Tag size={10} weight="fill" aria-hidden="true" />
            −{formatCurrency(mess.pricing.discountAmount)}
          </span>
        )}
      </div>
      <div className="px-1 pt-2 pb-1">
        <h3 className="truncate text-[13px] font-bold text-ink sm:text-[14px]">
          {mess.name}
        </h3>
        <div className="mt-0.5 flex items-center justify-between gap-1 text-[11px] text-ink-muted tabular-nums">
          <span className="inline-flex items-center gap-0.5 truncate">
            <MapPin size={12} weight="fill" className="shrink-0 text-terracotta/85" aria-hidden="true" />
            {formatDistance(mess.distanceMeters)}
          </span>
          <span className="font-bold text-ink">
            {formatCurrency(mess.pricing.finalPrice)}
          </span>
        </div>
      </div>
    </Link>
  );
}
