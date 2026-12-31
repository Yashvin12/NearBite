export type DietaryPreference = "veg" | "non-veg" | "jain";

export type MealCategory = "all" | "veg" | "non-veg" | "tiffin" | "student-mess" | "jain";

export type SortOption =
  | "nearest"
  | "lowest_final_price"
  | "best_value"
  | "highest_rated"
  | "most_ordered"
  | "most_visited"
  | "currently_available";

export interface Coupon {
  code: string;
  title: string;
  discountType: "flat" | "percent";
  discountValue: number;
  maxDiscountCap?: number;
  minOrderValue: number;
  applicableCategories: DietaryPreference[];
  expiresAt: string; // ISO date string
  usageCount: number;
  usageLimit: number;
  isActive: boolean;
}

export interface RejectedCoupon {
  code: string;
  reason: string;
}

export interface EffectivePriceBreakdown {
  originalPrice: number;
  discountAmount: number;
  finalPrice: number;
  appliedCoupon: Coupon | null;
  rejectedCoupons: RejectedCoupon[];
}

export interface RatingBreakdown {
  overall: number;
  reviewCount: number;
  taste: number;
  hygiene: number;
  quantity: number;
  affordability: number;
}

export interface MealSlot {
  label: string;
  timeWindow: string;
  items: string[];
  quantityNote: string;
}

export interface WeeklyMenuEntry {
  dayKey: string;
  dayShort: string;
  dateLabel: string;
  dietary: DietaryPreference;
  lunch: MealSlot;
  dinner: MealSlot;
}

export interface MessListing {
  id: string;
  name: string;
  locality: string;
  address: string;
  distanceMeters: number;
  isOpen: boolean;
  isVerified: boolean;
  closesAt: string;
  timings: string;
  mealPlan: string;
  phone: string;
  coordinates: {
    lat: number;
    lng: number;
  };
  categories: MealCategory[];
  dietary: DietaryPreference;
  tags: string[];
  about: string;
  heroImages: string[];
  thumbnail: string;
  menuImage: string;
  signatureThaliName: string;
  originalPrice: number;
  verifiedItemCount: number;
  orderCount: number;
  visitCount: number;
  ratings: RatingBreakdown;
  coupons: Coupon[];
  weeklyMenu: WeeklyMenuEntry[];
}

export interface DiscoveryQuery {
  locality?: string;
  lat?: number;
  lng?: number;
  q?: string;
  category?: MealCategory;
  dietary?: DietaryPreference | "all";
  openOnly?: boolean;
  maxDistanceKm?: number;
  maxPrice?: number;
  minItems?: number;
  sortBy?: SortOption;
}

export interface LocalityOption {
  name: string;
  lat: number;
  lng: number;
}

export interface RankedMess extends MessListing {
  pricing: EffectivePriceBreakdown;
  bestValueScore?: number;
  thaliItems?: string[];
}
