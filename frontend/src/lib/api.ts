import { PREVIEW_LOCALITIES, PREVIEW_MESSES } from "@/data/previewCatalog";
import { evaluateEffectivePrice } from "@/lib/pricing";
import type {
  AdminAnomaliesReport,
  AdminBroadcastResult,
  AdminComplaintRecord,
  AdminComplaintStatus,
  AdminKPIs,
  AdminMapData,
  AdminMessRecord,
  AdminMessVerifyResult,
  AdminPricingMonitor,
  AdminRegionConfig,
  VerificationStatus,
} from "@/types/admin";
import type {
  AdminSummary,
  AuthTokenResponse,
  AuthUser,
  OtpPurpose,
  OtpRequestResponse,
  OwnerSummary,
  RegisterInput,
} from "@/types/auth";
import type {
  ChatbotMessagePayload,
  ChatbotMessageResponse,
} from "@/types/chatbot";
import type {
  ComplaintCategory,
  ComplaintRecord,
  FavouriteItem,
  FavouriteToggleResult,
  MessReviewsSummary,
  NotificationItem,
  NotificationsPayload,
  OrderRecord,
  QrTokenResult,
  ReviewEligibility,
  SubscriptionPlan,
  SubscriptionRecord,
  VerifiedReviewRecord,
  VerifiedVisitRecord,
} from "@/types/engagement";
import type {
  Coupon,
  DietaryPreference,
  DiscoveryQuery,
  LocalityOption,
  MealCategory,
  MessListing,
  RankedMess,
  WeeklyMenuEntry,
} from "@/types/nearbite";
import type {
  AICommandResponse,
  AuditLogRecord,
  DailyExpenseListResult,
  DailyExpenseRecord,
  DietaryPref,
  DiscountType,
  InventoryItemRecord,
  InventoryListResult,
  OwnerAnalytics,
  OwnerComplaintRecord,
  OwnerComplaintStatus,
  OwnerCoupon,
  OwnerMenuItem,
  OwnerMess,
  OwnerOrderRecord,
  OwnerSubscriptionRecord,
  OwnerThali,
  ProposalApproveResult,
  ProposalRecord,
  ProposalRejectResult,
  ProposalStatus,
} from "@/types/owner";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL;

const FALLBACK_LOCALITY_COORDS: LocalityOption[] = [
  { name: "Deccan", lat: 18.5167, lng: 73.8415 },
  { name: "Kothrud", lat: 18.5074, lng: 73.8077 },
  { name: "Shivajinagar", lat: 18.5308, lng: 73.8475 },
  { name: "FC Road", lat: 18.5236, lng: 73.8411 },
  { name: "Viman Nagar", lat: 18.5679, lng: 73.9143 },
];

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function requireApiBaseUrl(): string {
  if (!API_BASE_URL) {
    throw new ApiError(0, "Backend API URL is not configured (set NEXT_PUBLIC_API_URL).");
  }
  return API_BASE_URL.replace(/\/+$/, "");
}

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: unknown };
    if (typeof data.detail === "string" && data.detail.trim().length > 0) {
      return data.detail;
    }
  } catch {
    // Non-JSON error body falls back to HTTP status text below.
  }
  return `${fallback} (${res.status})`;
}

async function apiRequest<T>(
  path: string,
  init: RequestInit,
  fallbackError: string,
): Promise<T> {
  const base = requireApiBaseUrl();
  const res = await fetch(`${base}${path}`, init);
  if (!res.ok) {
    throw new ApiError(res.status, await parseErrorDetail(res, fallbackError));
  }
  return (await res.json()) as T;
}

/**
 * Preview mode is permitted strictly in non-production when NEXT_PUBLIC_API_URL is unset.
 * Production builds and API-configured environments always query the FastAPI backend
 * and surface explicit errors rather than falling back to fixture data.
 */
export function isPreviewMode(): boolean {
  return !API_BASE_URL && process.env.NODE_ENV !== "production";
}

function canUsePreviewFallback(): boolean {
  return isPreviewMode();
}

export function getLocalities(): string[] {
  return PREVIEW_LOCALITIES;
}

export function getDefaultLocalityOptions(): LocalityOption[] {
  return FALLBACK_LOCALITY_COORDS;
}

interface BackendCoupon {
  code: string;
  title: string;
  discount_type: "flat" | "percent";
  discount_value: number;
  max_discount_cap: number | null;
  min_order_value: number;
  applicable_categories: DietaryPreference[];
  expires_at: string;
  usage_count: number;
  usage_limit: number;
  is_active: boolean;
}

interface BackendMealSlot {
  label: string;
  time_window: string;
  items: string[];
  quantity_note: string;
}

interface BackendWeeklyMenuDay {
  day_key: string;
  day_short: string;
  date_label: string;
  dietary: DietaryPreference;
  lunch: BackendMealSlot;
  dinner: BackendMealSlot;
}

interface BackendDiscoveredMess {
  id: string;
  mess_id: number;
  slug: string;
  name: string;
  locality: string;
  address: string;
  distance_meters: number;
  distance_km: number;
  is_open: boolean;
  is_verified: boolean;
  closes_at: string;
  timings: string;
  meal_plan: string;
  phone: string;
  coordinates: { lat: number; lng: number };
  categories: MealCategory[];
  dietary: DietaryPreference;
  tags: string[];
  about: string;
  hero_images: string[];
  thumbnail: string;
  menu_image: string;
  signature_thali_id: number;
  signature_thali_name: string;
  thali_items: string[];
  original_price: number;
  effective_price: number;
  verified_item_count: number;
  order_count: number;
  visit_count: number;
  best_value_score: number;
  ratings: {
    overall: number;
    review_count: number;
    taste: number;
    hygiene: number;
    quantity: number;
    affordability: number;
  };
  coupons: BackendCoupon[];
  pricing: {
    original_price: number;
    discount_amount: number;
    fee_amount: number;
    final_price: number;
    applied_coupon: BackendCoupon | null;
    rejected_coupons: { code: string; reason: string }[];
  };
  weekly_menu: BackendWeeklyMenuDay[];
}

function mapCoupon(coupon: BackendCoupon): Coupon {
  return {
    code: coupon.code,
    title: coupon.title,
    discountType: coupon.discount_type,
    discountValue: coupon.discount_value,
    maxDiscountCap: coupon.max_discount_cap ?? undefined,
    minOrderValue: coupon.min_order_value,
    applicableCategories: coupon.applicable_categories,
    expiresAt: coupon.expires_at,
    usageCount: coupon.usage_count,
    usageLimit: coupon.usage_limit,
    isActive: coupon.is_active,
  };
}

function mapWeeklyMenuDay(day: BackendWeeklyMenuDay): WeeklyMenuEntry {
  return {
    dayKey: day.day_key,
    dayShort: day.day_short,
    dateLabel: day.date_label,
    dietary: day.dietary,
    lunch: {
      label: day.lunch.label,
      timeWindow: day.lunch.time_window,
      items: day.lunch.items,
      quantityNote: day.lunch.quantity_note,
    },
    dinner: {
      label: day.dinner.label,
      timeWindow: day.dinner.time_window,
      items: day.dinner.items,
      quantityNote: day.dinner.quantity_note,
    },
  };
}

function mapDiscoveredMess(raw: BackendDiscoveredMess): RankedMess {
  return {
    id: raw.slug || raw.id,
    name: raw.name,
    locality: raw.locality,
    address: raw.address,
    distanceMeters: raw.distance_meters,
    isOpen: raw.is_open,
    isVerified: raw.is_verified,
    closesAt: raw.closes_at,
    timings: raw.timings,
    mealPlan: raw.meal_plan,
    phone: raw.phone,
    coordinates: raw.coordinates,
    categories: raw.categories,
    dietary: raw.dietary,
    tags: raw.tags,
    about: raw.about,
    heroImages: raw.hero_images,
    thumbnail: raw.thumbnail,
    menuImage: raw.menu_image,
    signatureThaliName: raw.signature_thali_name,
    thaliItems: raw.thali_items,
    originalPrice: raw.original_price,
    verifiedItemCount: raw.verified_item_count,
    orderCount: raw.order_count,
    visitCount: raw.visit_count,
    bestValueScore: raw.best_value_score,
    ratings: {
      overall: raw.ratings.overall,
      reviewCount: raw.ratings.review_count,
      taste: raw.ratings.taste,
      hygiene: raw.ratings.hygiene,
      quantity: raw.ratings.quantity,
      affordability: raw.ratings.affordability,
    },
    coupons: raw.coupons.map(mapCoupon),
    pricing: {
      originalPrice: raw.pricing.original_price,
      discountAmount: raw.pricing.discount_amount,
      finalPrice: raw.pricing.final_price,
      appliedCoupon: raw.pricing.applied_coupon
        ? mapCoupon(raw.pricing.applied_coupon)
        : null,
      rejectedCoupons: raw.pricing.rejected_coupons,
    },
    weeklyMenu: raw.weekly_menu.map(mapWeeklyMenuDay),
  };
}

function rankMess(mess: MessListing): RankedMess {
  return {
    ...mess,
    pricing: evaluateEffectivePrice(mess.originalPrice, mess.dietary, mess.coupons),
  };
}

function computeBestValueScore(m: RankedMess): number {
  const priceScore = Math.max(0, 140 - m.pricing.finalPrice) * 1.1;
  const itemScore = m.verifiedItemCount * 6;
  const ratingScore = m.ratings.overall * 14;
  const distancePenalty = (m.distanceMeters / 1000) * 12;
  const popularityScore = Math.min(18, Math.log10(m.orderCount + 1) * 7);
  return priceScore + itemScore + ratingScore + popularityScore - distancePenalty;
}

export function queryPreviewMesses(query: DiscoveryQuery = {}): RankedMess[] {
  const searchTerm = query.q?.trim().toLowerCase() ?? "";

  let results = PREVIEW_MESSES.map(rankMess);

  if (query.category && query.category !== "all") {
    results = results.filter((m) => m.categories.includes(query.category!));
  }

  if (query.dietary && query.dietary !== "all") {
    results = results.filter((m) => m.dietary === query.dietary);
  }

  if (query.openOnly) {
    results = results.filter((m) => m.isOpen);
  }

  if (query.maxDistanceKm !== undefined) {
    results = results.filter((m) => m.distanceMeters <= query.maxDistanceKm! * 1000);
  }

  if (query.maxPrice !== undefined) {
    results = results.filter((m) => m.pricing.finalPrice <= query.maxPrice!);
  }

  if (query.minItems !== undefined) {
    results = results.filter((m) => m.verifiedItemCount >= query.minItems!);
  }

  if (searchTerm.length > 0) {
    results = results.filter((m) => {
      const haystack = [
        m.name,
        m.locality,
        m.signatureThaliName,
        ...m.tags,
        ...m.weeklyMenu.flatMap((d) => [...d.lunch.items, ...d.dinner.items]),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(searchTerm);
    });
  }

  switch (query.sortBy ?? "nearest") {
    case "lowest_final_price":
      results.sort((a, b) => a.pricing.finalPrice - b.pricing.finalPrice || a.distanceMeters - b.distanceMeters);
      break;
    case "highest_rated":
      results.sort((a, b) => b.ratings.overall - a.ratings.overall || b.ratings.reviewCount - a.ratings.reviewCount);
      break;
    case "most_ordered":
      results.sort((a, b) => b.orderCount - a.orderCount);
      break;
    case "most_visited":
      results.sort((a, b) => b.visitCount - a.visitCount);
      break;
    case "currently_available":
      results.sort((a, b) => Number(b.isOpen) - Number(a.isOpen) || a.distanceMeters - b.distanceMeters);
      break;
    case "best_value":
      results.sort((a, b) => computeBestValueScore(b) - computeBestValueScore(a));
      break;
    case "nearest":
    default:
      results.sort((a, b) => a.distanceMeters - b.distanceMeters);
      break;
  }

  return results;
}

export function getPreviewMessById(id: string): RankedMess | null {
  const found = PREVIEW_MESSES.find((m) => m.id === id);
  return found ? rankMess(found) : null;
}

function authHeader(token?: string | null): HeadersInit | undefined {
  return token ? { Authorization: `Bearer ${token}` } : undefined;
}

export async function fetchLocalities(): Promise<LocalityOption[]> {
  if (canUsePreviewFallback()) {
    return FALLBACK_LOCALITY_COORDS;
  }
  return apiRequest<LocalityOption[]>(
    "/api/discovery/localities",
    { cache: "no-store" },
    "Localities request failed",
  );
}

export async function fetchDiscovery(
  query: DiscoveryQuery = {},
  token?: string | null,
): Promise<RankedMess[]> {
  if (canUsePreviewFallback()) {
    return queryPreviewMesses(query);
  }
  const params = new URLSearchParams();
  if (query.q) params.set("q", query.q);
  if (query.locality) params.set("locality", query.locality);
  if (query.lat !== undefined) params.set("lat", String(query.lat));
  if (query.lng !== undefined) params.set("lng", String(query.lng));
  if (query.category && query.category !== "all") params.set("category", query.category);
  if (query.dietary && query.dietary !== "all") params.set("dietary", query.dietary);
  if (query.maxDistanceKm !== undefined) params.set("radius_km", String(query.maxDistanceKm));
  if (query.maxPrice !== undefined) params.set("max_price", String(query.maxPrice));
  if (query.minItems !== undefined) params.set("min_items", String(query.minItems));
  if (query.openOnly) params.set("open_only", "true");
  if (query.sortBy) params.set("sort_by", query.sortBy);

  const raw = await apiRequest<BackendDiscoveredMess[]>(
    `/api/discovery?${params.toString()}`,
    { cache: "no-store", headers: authHeader(token) },
    "Discovery request failed",
  );
  return raw.map(mapDiscoveredMess);
}

export async function fetchMessById(
  id: string,
  coords?: { lat: number; lng: number } | null,
  token?: string | null,
): Promise<RankedMess | null> {
  if (canUsePreviewFallback()) {
    return getPreviewMessById(id);
  }
  const params = new URLSearchParams();
  if (coords) {
    params.set("lat", String(coords.lat));
    params.set("lng", String(coords.lng));
  }
  const suffix = params.toString() ? `?${params.toString()}` : "";
  try {
    const raw = await apiRequest<BackendDiscoveredMess>(
      `/api/messes/${encodeURIComponent(id)}${suffix}`,
      { cache: "no-store", headers: authHeader(token) },
      "Mess detail request failed",
    );
    return mapDiscoveredMess(raw);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return null;
    }
    throw err;
  }
}

export async function fetchComparison(
  ids: string[],
  coords?: { lat: number; lng: number } | null,
  token?: string | null,
): Promise<RankedMess[]> {
  if (ids.length === 0) {
    return [];
  }
  if (canUsePreviewFallback()) {
    return queryPreviewMesses()
      .filter((m) => ids.includes(m.id))
      .sort((a, b) => a.pricing.finalPrice - b.pricing.finalPrice);
  }
  const params = new URLSearchParams({ ids: ids.join(",") });
  if (coords) {
    params.set("lat", String(coords.lat));
    params.set("lng", String(coords.lng));
  }
  const raw = await apiRequest<BackendDiscoveredMess[]>(
    `/api/discovery/compare?${params.toString()}`,
    { cache: "no-store", headers: authHeader(token) },
    "Comparison request failed",
  );
  return raw.map(mapDiscoveredMess);
}

export function requestOtp(
  identifier: string,
  purpose: OtpPurpose = "register",
): Promise<OtpRequestResponse> {
  return apiRequest<OtpRequestResponse>(
    "/api/auth/otp/request",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, purpose }),
    },
    "OTP request failed",
  );
}

export async function verifyOtp(
  identifier: string,
  code: string,
  purpose: OtpPurpose = "register",
): Promise<boolean> {
  const data = await apiRequest<{ verified: boolean }>(
    "/api/auth/otp/verify",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, purpose, code }),
    },
    "OTP verification failed",
  );
  return data.verified;
}

export function registerUser(input: RegisterInput): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>(
    "/api/auth/register",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    "Registration failed",
  );
}

export function loginUser(identifier: string, password: string): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>(
    "/api/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, password }),
    },
    "Sign in failed",
  );
}

export function fetchCurrentUser(token: string): Promise<AuthUser> {
  return apiRequest<AuthUser>(
    "/api/auth/me",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Session check failed",
  );
}

export function fetchOwnerSummary(token: string): Promise<OwnerSummary> {
  return apiRequest<OwnerSummary>(
    "/api/owner/summary",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Owner summary request failed",
  );
}

export function fetchAdminSummary(token: string): Promise<AdminSummary> {
  return apiRequest<AdminSummary>(
    "/api/admin/summary",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Admin summary request failed",
  );
}

// ----------------------------------------------------------------------
// Orders & Repeat Orders (#4)
// ----------------------------------------------------------------------

export function placeOrder(
  token: string,
  input: { mess_id: string | number; thali_id?: number; coupon_code?: string },
): Promise<OrderRecord> {
  return apiRequest<OrderRecord>(
    "/api/orders",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not place order",
  );
}

export function fetchOrders(token: string): Promise<OrderRecord[]> {
  return apiRequest<OrderRecord[]>(
    "/api/orders",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load orders",
  );
}

export function repeatOrder(
  token: string,
  orderId: number,
  couponCode?: string,
): Promise<OrderRecord> {
  return apiRequest<OrderRecord>(
    `/api/orders/${orderId}/repeat`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(couponCode ? { coupon_code: couponCode } : {}),
    },
    "Could not repeat order",
  );
}

export function cancelOrder(token: string, orderId: number): Promise<OrderRecord> {
  return apiRequest<OrderRecord>(
    `/api/orders/${orderId}/cancel`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not cancel order",
  );
}

// ----------------------------------------------------------------------
// Subscriptions (#4)
// ----------------------------------------------------------------------

export function createSubscription(
  token: string,
  input: { mess_id: string | number; thali_id?: number; plan_type: SubscriptionPlan; start_date?: string },
): Promise<SubscriptionRecord> {
  return apiRequest<SubscriptionRecord>(
    "/api/subscriptions",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not create subscription",
  );
}

export function fetchSubscriptions(token: string): Promise<SubscriptionRecord[]> {
  return apiRequest<SubscriptionRecord[]>(
    "/api/subscriptions",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load subscriptions",
  );
}

export function cancelSubscription(
  token: string,
  subscriptionId: number,
): Promise<SubscriptionRecord> {
  return apiRequest<SubscriptionRecord>(
    `/api/subscriptions/${subscriptionId}/cancel`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not cancel subscription",
  );
}

// ----------------------------------------------------------------------
// QR Verified Visits (#4)
// ----------------------------------------------------------------------

export function issueQrToken(token: string, messId: string): Promise<QrTokenResult> {
  return apiRequest<QrTokenResult>(
    `/api/messes/${encodeURIComponent(messId)}/qr-token`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not issue QR token",
  );
}

export function verifyQrVisit(
  token: string,
  input: { mess_id: string | number; token: string },
): Promise<VerifiedVisitRecord> {
  return apiRequest<VerifiedVisitRecord>(
    "/api/visits/verify",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "QR verification failed",
  );
}

export function fetchVerifiedVisits(token: string): Promise<VerifiedVisitRecord[]> {
  return apiRequest<VerifiedVisitRecord[]>(
    "/api/visits",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load verified visits",
  );
}

// ----------------------------------------------------------------------
// Verified Reviews (#4)
// ----------------------------------------------------------------------

export function fetchMessReviews(messId: string): Promise<MessReviewsSummary> {
  return apiRequest<MessReviewsSummary>(
    `/api/messes/${encodeURIComponent(messId)}/reviews`,
    { cache: "no-store" },
    "Could not load reviews",
  );
}

export function fetchReviewEligibility(
  token: string,
  messId: string,
): Promise<ReviewEligibility> {
  return apiRequest<ReviewEligibility>(
    `/api/messes/${encodeURIComponent(messId)}/reviews/eligibility`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not check review eligibility",
  );
}

export function submitVerifiedReview(
  token: string,
  messId: string,
  input: {
    taste: number;
    hygiene: number;
    quantity: number;
    affordability: number;
    comment: string;
  },
): Promise<VerifiedReviewRecord> {
  return apiRequest<VerifiedReviewRecord>(
    `/api/messes/${encodeURIComponent(messId)}/reviews`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not submit review",
  );
}

// ----------------------------------------------------------------------
// Favourites (#4)
// ----------------------------------------------------------------------

export function fetchFavourites(token: string): Promise<FavouriteItem[]> {
  return apiRequest<FavouriteItem[]>(
    "/api/favourites",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load favourites",
  );
}

export function toggleFavouriteApi(
  token: string,
  messId: string,
): Promise<FavouriteToggleResult> {
  return apiRequest<FavouriteToggleResult>(
    `/api/favourites/${encodeURIComponent(messId)}/toggle`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not update favourite",
  );
}

// ----------------------------------------------------------------------
// Notifications (#4)
// ----------------------------------------------------------------------

export function fetchNotifications(token: string): Promise<NotificationsPayload> {
  return apiRequest<NotificationsPayload>(
    "/api/notifications",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load notifications",
  );
}

export function markNotificationRead(
  token: string,
  notificationId: number,
): Promise<NotificationItem> {
  return apiRequest<NotificationItem>(
    `/api/notifications/${notificationId}/read`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not mark notification read",
  );
}

export function markAllNotificationsRead(
  token: string,
): Promise<{ updated_count: number }> {
  return apiRequest<{ updated_count: number }>(
    "/api/notifications/read-all",
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not mark notifications read",
  );
}

// ----------------------------------------------------------------------
// Complaints (#4)
// ----------------------------------------------------------------------

export function createComplaint(
  token: string,
  input: { mess_id: string | number; category: ComplaintCategory; description: string },
): Promise<ComplaintRecord> {
  return apiRequest<ComplaintRecord>(
    "/api/complaints",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not submit complaint",
  );
}

export function fetchComplaints(token: string): Promise<ComplaintRecord[]> {
  return apiRequest<ComplaintRecord[]>(
    "/api/complaints",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load complaints",
  );
}

// ----------------------------------------------------------------------
// Mess Owner Portal & AI Command Assistant (#5)
// ----------------------------------------------------------------------

export function fetchOwnerMesses(token: string): Promise<OwnerMess[]> {
  return apiRequest<OwnerMess[]>(
    "/api/owner/messes",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load managed messes",
  );
}

export function submitOwnerAIText(
  token: string,
  input: { mess_id: number; text: string },
): Promise<AICommandResponse> {
  return apiRequest<AICommandResponse>(
    "/api/owner/ai/text",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "AI command failed",
  );
}

export function submitOwnerAIVoice(
  token: string,
  messId: number,
  file: File,
): Promise<AICommandResponse> {
  const form = new FormData();
  form.append("mess_id", String(messId));
  form.append("file", file);
  return apiRequest<AICommandResponse>(
    "/api/owner/ai/voice",
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    },
    "Voice command upload failed",
  );
}

export function submitOwnerAIOCR(
  token: string,
  messId: number,
  file: File,
): Promise<AICommandResponse> {
  const form = new FormData();
  form.append("mess_id", String(messId));
  form.append("file", file);
  return apiRequest<AICommandResponse>(
    "/api/owner/ai/ocr",
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    },
    "Menu OCR upload failed",
  );
}

export function fetchOwnerProposals(
  token: string,
  params?: { messId?: number; status?: ProposalStatus },
): Promise<ProposalRecord[]> {
  const qs = new URLSearchParams();
  if (params?.messId !== undefined) qs.set("mess_id", String(params.messId));
  if (params?.status) qs.set("status", params.status);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<ProposalRecord[]>(
    `/api/owner/proposals${query}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load change proposals",
  );
}

export function approveOwnerProposal(
  token: string,
  proposalId: number,
  editedPayload?: Record<string, unknown>,
): Promise<ProposalApproveResult> {
  return apiRequest<ProposalApproveResult>(
    `/api/owner/proposals/${proposalId}/approve`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(editedPayload ? { edited_payload: editedPayload } : {}),
    },
    "Could not approve proposal",
  );
}

export function rejectOwnerProposal(
  token: string,
  proposalId: number,
  reason?: string,
): Promise<ProposalRejectResult> {
  return apiRequest<ProposalRejectResult>(
    `/api/owner/proposals/${proposalId}/reject`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(reason ? { reason } : {}),
    },
    "Could not reject proposal",
  );
}

export function updateOwnerMessClosure(
  token: string,
  messId: number,
  input: { is_open: boolean; reason?: string },
): Promise<{ mess_id: number; name: string; is_open: boolean; reason: string | null }> {
  return apiRequest(
    `/api/owner/messes/${messId}/closure`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update mess status",
  );
}

export function fetchOwnerMenuItems(token: string, messId: number): Promise<OwnerMenuItem[]> {
  return apiRequest<OwnerMenuItem[]>(
    `/api/owner/messes/${messId}/menu-items`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load menu items",
  );
}

export function createOwnerMenuItem(
  token: string,
  messId: number,
  input: { name: string; dietary_preference: DietaryPref; quantity_note?: string; is_available?: boolean },
): Promise<OwnerMenuItem> {
  return apiRequest<OwnerMenuItem>(
    `/api/owner/messes/${messId}/menu-items`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not add menu item",
  );
}

export function updateOwnerMenuItem(
  token: string,
  itemId: number,
  input: Partial<{ name: string; dietary_preference: DietaryPref; quantity_note: string; is_available: boolean }>,
): Promise<OwnerMenuItem> {
  return apiRequest<OwnerMenuItem>(
    `/api/owner/menu-items/${itemId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update menu item",
  );
}

export function deleteOwnerMenuItem(token: string, itemId: number): Promise<void> {
  return apiRequest<void>(
    `/api/owner/menu-items/${itemId}`,
    {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not delete menu item",
  );
}

export function fetchOwnerThalis(token: string, messId: number): Promise<OwnerThali[]> {
  return apiRequest<OwnerThali[]>(
    `/api/owner/messes/${messId}/thalis`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load thalis",
  );
}

export function updateOwnerThali(
  token: string,
  thaliId: number,
  input: Partial<{ name: string; original_price: number; is_available: boolean; dietary_preference: DietaryPref }>,
): Promise<OwnerThali> {
  return apiRequest<OwnerThali>(
    `/api/owner/thalis/${thaliId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update thali",
  );
}

export function fetchOwnerCoupons(token: string, messId: number): Promise<OwnerCoupon[]> {
  return apiRequest<OwnerCoupon[]>(
    `/api/owner/messes/${messId}/coupons`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load coupons",
  );
}

export function createOwnerCoupon(
  token: string,
  messId: number,
  input: {
    code: string;
    title: string;
    discount_type: DiscountType;
    discount_value: number;
    min_order_value?: number;
    max_discount_cap?: number;
    usage_limit?: number;
    per_customer_limit?: number;
  },
): Promise<OwnerCoupon> {
  return apiRequest<OwnerCoupon>(
    `/api/owner/messes/${messId}/coupons`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not create coupon",
  );
}

export function updateOwnerCoupon(
  token: string,
  couponId: number,
  input: Partial<{ title: string; is_active: boolean; usage_limit: number }>,
): Promise<OwnerCoupon> {
  return apiRequest<OwnerCoupon>(
    `/api/owner/coupons/${couponId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update coupon",
  );
}

export function fetchOwnerInventory(token: string, messId: number): Promise<InventoryListResult> {
  return apiRequest<InventoryListResult>(
    `/api/owner/messes/${messId}/inventory`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load inventory",
  );
}

export function createOwnerInventoryItem(
  token: string,
  messId: number,
  input: { name: string; quantity: number; unit: string; reorder_threshold: number },
): Promise<InventoryItemRecord> {
  return apiRequest<InventoryItemRecord>(
    `/api/owner/messes/${messId}/inventory`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not add inventory item",
  );
}

export function updateOwnerInventoryItem(
  token: string,
  itemId: number,
  input: Partial<{ quantity: number; reorder_threshold: number }>,
): Promise<InventoryItemRecord> {
  return apiRequest<InventoryItemRecord>(
    `/api/owner/inventory/${itemId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update inventory item",
  );
}

export function deleteOwnerInventoryItem(token: string, itemId: number): Promise<void> {
  return apiRequest<void>(
    `/api/owner/inventory/${itemId}`,
    {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not delete inventory item",
  );
}

export function fetchOwnerExpenses(
  token: string,
  messId: number,
  days = 30,
): Promise<DailyExpenseListResult> {
  return apiRequest<DailyExpenseListResult>(
    `/api/owner/messes/${messId}/expenses?days=${days}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load daily expenses",
  );
}

export function createOwnerExpense(
  token: string,
  messId: number,
  input: { category: string; amount: number; expense_date?: string; note?: string },
): Promise<DailyExpenseRecord> {
  return apiRequest<DailyExpenseRecord>(
    `/api/owner/messes/${messId}/expenses`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not add expense",
  );
}

export function deleteOwnerExpense(token: string, expenseId: number): Promise<void> {
  return apiRequest<void>(
    `/api/owner/expenses/${expenseId}`,
    {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not delete expense",
  );
}

export function fetchOwnerSubscriptions(
  token: string,
  messId: number,
): Promise<OwnerSubscriptionRecord[]> {
  return apiRequest<OwnerSubscriptionRecord[]>(
    `/api/owner/messes/${messId}/subscriptions`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load subscriptions",
  );
}

export function fetchOwnerOrders(token: string, messId: number): Promise<OwnerOrderRecord[]> {
  return apiRequest<OwnerOrderRecord[]>(
    `/api/owner/messes/${messId}/orders`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load orders",
  );
}

export function completeOwnerOrder(token: string, orderId: number): Promise<OrderRecord> {
  return apiRequest<OrderRecord>(
    `/api/orders/${orderId}/complete`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
    "Could not mark order complete",
  );
}

export function fetchOwnerComplaints(
  token: string,
  messId?: number,
): Promise<OwnerComplaintRecord[]> {
  const qs = messId !== undefined ? `?mess_id=${messId}` : "";
  return apiRequest<OwnerComplaintRecord[]>(
    `/api/owner/complaints${qs}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load complaints",
  );
}

export function respondOwnerComplaint(
  token: string,
  complaintId: number,
  input: { owner_response: string; status?: OwnerComplaintStatus },
): Promise<OwnerComplaintRecord> {
  return apiRequest<OwnerComplaintRecord>(
    `/api/owner/complaints/${complaintId}/respond`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not send response",
  );
}

export function fetchOwnerAuditLogs(token: string, messId?: number): Promise<AuditLogRecord[]> {
  const qs = messId !== undefined ? `?mess_id=${messId}` : "";
  return apiRequest<AuditLogRecord[]>(
    `/api/owner/audit-logs${qs}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load audit logs",
  );
}

export function fetchOwnerAnalytics(token: string, messId?: number): Promise<OwnerAnalytics> {
  const qs = messId !== undefined ? `?mess_id=${messId}` : "";
  return apiRequest<OwnerAnalytics>(
    `/api/owner/analytics${qs}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load owner analytics",
  );
}

// ----------------------------------------------------------------------
// Regional Admin Portal API (#6)
// ----------------------------------------------------------------------

export function updateAdminRegionRadius(
  token: string,
  radiusKm: number,
): Promise<AdminRegionConfig> {
  return apiRequest<AdminRegionConfig>(
    "/api/admin/region",
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ radius_km: radiusKm }),
    },
    "Could not update Region radius",
  );
}

export function fetchAdminKPIs(token: string): Promise<AdminKPIs> {
  return apiRequest<AdminKPIs>(
    "/api/admin/kpis",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load regional KPIs",
  );
}

export function fetchAdminMesses(
  token: string,
  filters?: { status?: VerificationStatus; isOpen?: boolean; search?: string },
): Promise<AdminMessRecord[]> {
  const params = new URLSearchParams();
  if (filters?.status) params.set("verification_status", filters.status);
  if (filters?.isOpen !== undefined) params.set("is_open", String(filters.isOpen));
  if (filters?.search?.trim()) params.set("search", filters.search.trim());
  const qs = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<AdminMessRecord[]>(
    `/api/admin/messes${qs}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load regional messes",
  );
}

export function verifyAdminMess(
  token: string,
  messId: number,
  input: { status: "approved" | "rejected"; notes?: string },
): Promise<AdminMessVerifyResult> {
  return apiRequest<AdminMessVerifyResult>(
    `/api/admin/messes/${messId}/verify`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update mess verification",
  );
}

export function fetchAdminMapData(token: string): Promise<AdminMapData> {
  return apiRequest<AdminMapData>(
    "/api/admin/map",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load regional map data",
  );
}

export function fetchAdminPricingMonitor(token: string): Promise<AdminPricingMonitor> {
  return apiRequest<AdminPricingMonitor>(
    "/api/admin/pricing-monitor",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load pricing and coupon monitor",
  );
}

export function fetchAdminComplaints(
  token: string,
  filters?: { status?: AdminComplaintStatus; category?: string; messId?: number },
): Promise<AdminComplaintRecord[]> {
  const params = new URLSearchParams();
  if (filters?.status) params.set("status", filters.status);
  if (filters?.category?.trim()) params.set("category", filters.category.trim());
  if (filters?.messId !== undefined) params.set("mess_id", String(filters.messId));
  const qs = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<AdminComplaintRecord[]>(
    `/api/admin/complaints${qs}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load regional complaints",
  );
}

export function updateAdminComplaint(
  token: string,
  complaintId: number,
  input: { status: AdminComplaintStatus; admin_notes?: string },
): Promise<AdminComplaintRecord> {
  return apiRequest<AdminComplaintRecord>(
    `/api/admin/complaints/${complaintId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not update complaint status",
  );
}

export function broadcastAdminNotification(
  token: string,
  input: {
    title: string;
    body: string;
    notification_type?: string;
    owner_ids?: number[];
    verified_only?: boolean;
  },
): Promise<AdminBroadcastResult> {
  return apiRequest<AdminBroadcastResult>(
    "/api/admin/notifications/broadcast",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(input),
    },
    "Could not send owner broadcast",
  );
}

export function fetchAdminAnomalies(token: string): Promise<AdminAnomaliesReport> {
  return apiRequest<AdminAnomaliesReport>(
    "/api/admin/anomalies",
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
    "Could not load anomaly alerts",
  );
}

export async function downloadAdminReport(
  token: string,
  format: "json" | "csv",
): Promise<{ blob: Blob; filename: string }> {
  const baseUrl = requireApiBaseUrl();
  const res = await fetch(`${baseUrl}/api/admin/reports/export?format=${format}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new ApiError(res.status, await parseErrorDetail(res, "Could not export report"));
  }
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="([^"]+)"/);
  const filename = match?.[1] ?? `nearbite-region-report.${format}`;
  const blob = await res.blob();
  return { blob, filename };
}

// ----------------------------------------------------------------------
// Customer Discovery Chatbot (#12)
// ----------------------------------------------------------------------

export function sendChatbotMessage(
  payload: ChatbotMessagePayload,
  token?: string | null,
  signal?: AbortSignal,
): Promise<ChatbotMessageResponse> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  return apiRequest<ChatbotMessageResponse>(
    "/api/chatbot/message",
    {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      cache: "no-store",
      signal,
    },
    "Chatbot request failed",
  );
}
