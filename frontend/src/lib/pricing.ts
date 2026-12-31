import type {
  Coupon,
  DietaryPreference,
  EffectivePriceBreakdown,
  RejectedCoupon,
} from "@/types/nearbite";

/**
 * Preview client helper mirroring backend PricingEngine rules (ADR-0002).
 * Once ticket #3 (FastAPI /api/discovery) lands, effective prices come
 * strictly from the backend response — never trusted from the client.
 */
export function evaluateEffectivePrice(
  originalPrice: number,
  dietary: DietaryPreference,
  coupons: Coupon[],
  now: Date = new Date("2026-12-31T12:00:00+05:30"),
): EffectivePriceBreakdown {
  const rejectedCoupons: RejectedCoupon[] = [];
  let bestCoupon: Coupon | null = null;
  let bestDiscount = 0;

  for (const coupon of coupons) {
    if (!coupon.isActive) {
      rejectedCoupons.push({ code: coupon.code, reason: "Offer paused" });
      continue;
    }
    if (new Date(coupon.expiresAt).getTime() < now.getTime()) {
      rejectedCoupons.push({ code: coupon.code, reason: "Expired" });
      continue;
    }
    if (coupon.usageCount >= coupon.usageLimit) {
      rejectedCoupons.push({ code: coupon.code, reason: "Usage limit reached" });
      continue;
    }
    if (originalPrice < coupon.minOrderValue) {
      rejectedCoupons.push({
        code: coupon.code,
        reason: `Min order ₹${coupon.minOrderValue}`,
      });
      continue;
    }
    if (!coupon.applicableCategories.includes(dietary)) {
      rejectedCoupons.push({
        code: coupon.code,
        reason: `Only for ${coupon.applicableCategories.join(", ")}`,
      });
      continue;
    }

    const rawDiscount =
      coupon.discountType === "flat"
        ? coupon.discountValue
        : Math.round((originalPrice * coupon.discountValue) / 100);
    const cappedDiscount =
      coupon.maxDiscountCap !== undefined
        ? Math.min(rawDiscount, coupon.maxDiscountCap)
        : rawDiscount;
    const boundedDiscount = Math.max(0, Math.min(cappedDiscount, originalPrice));

    if (boundedDiscount > bestDiscount) {
      bestDiscount = boundedDiscount;
      bestCoupon = coupon;
    }
  }

  return {
    originalPrice,
    discountAmount: bestDiscount,
    finalPrice: originalPrice - bestDiscount,
    appliedCoupon: bestCoupon,
    rejectedCoupons,
  };
}

export function formatDistance(meters: number): string {
  if (meters < 1000) {
    return `${meters} m`;
  }
  const km = meters / 1000;
  return `${km % 1 === 0 ? km.toFixed(0) : km.toFixed(1)} km`;
}

export function formatCurrency(amount: number): string {
  return `₹${amount}`;
}
