import { PREVIEW_LOCALITIES, PREVIEW_MESSES } from "@/data/previewCatalog";
import { evaluateEffectivePrice } from "@/lib/pricing";
import type {
  AuthTokenResponse,
  AuthUser,
  OtpPurpose,
  OtpRequestResponse,
  RegisterInput,
} from "@/types/auth";
import type { DiscoveryQuery, MessListing, RankedMess } from "@/types/nearbite";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL;

function requireApiBaseUrl(): string {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured (set NEXT_PUBLIC_API_URL).");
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
    // Fallback to generic HTTP error text when body is not JSON.
  }
  return `${fallback} (${res.status})`;
}

/**
 * Centralized NearBite API client seam.
 * When NEXT_PUBLIC_API_URL points at the FastAPI backend (tickets #2/#3),
 * discovery calls hit the real backend; otherwise the UI falls back to the
 * explicitly marked preview catalog so designers & teammates can iterate immediately.
 */
export function isPreviewMode(): boolean {
  return !API_BASE_URL;
}

export function getLocalities(): string[] {
  return PREVIEW_LOCALITIES;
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
    // Crucial NearBite rule: budget filters compare Effective Price, not Original Price.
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

export async function fetchDiscovery(query: DiscoveryQuery = {}): Promise<RankedMess[]> {
  if (!API_BASE_URL) {
    return queryPreviewMesses(query);
  }
  const params = new URLSearchParams();
  if (query.q) params.set("q", query.q);
  if (query.dietary && query.dietary !== "all") params.set("dietary", query.dietary);
  if (query.maxDistanceKm !== undefined) params.set("radius_km", String(query.maxDistanceKm));
  if (query.maxPrice !== undefined) params.set("max_price", String(query.maxPrice));
  if (query.minItems !== undefined) params.set("min_items", String(query.minItems));
  if (query.openOnly) params.set("open_only", "true");
  if (query.sortBy) params.set("sort_by", query.sortBy);

  const res = await fetch(`${API_BASE_URL}/api/discovery?${params.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Discovery request failed (${res.status})`);
  }
  return (await res.json()) as RankedMess[];
}

export async function requestOtp(
  identifier: string,
  purpose: OtpPurpose = "register",
): Promise<OtpRequestResponse> {
  const base = requireApiBaseUrl();
  const res = await fetch(`${base}/api/auth/otp/request`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ identifier, purpose }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "OTP request failed"));
  }
  return (await res.json()) as OtpRequestResponse;
}

export async function verifyOtp(
  identifier: string,
  code: string,
  purpose: OtpPurpose = "register",
): Promise<boolean> {
  const base = requireApiBaseUrl();
  const res = await fetch(`${base}/api/auth/otp/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ identifier, purpose, code }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "OTP verification failed"));
  }
  const data = (await res.json()) as { verified: boolean };
  return data.verified;
}

export async function registerUser(input: RegisterInput): Promise<AuthTokenResponse> {
  const base = requireApiBaseUrl();
  const res = await fetch(`${base}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Registration failed"));
  }
  return (await res.json()) as AuthTokenResponse;
}

export async function loginUser(
  identifier: string,
  password: string,
): Promise<AuthTokenResponse> {
  const base = requireApiBaseUrl();
  const res = await fetch(`${base}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ identifier, password }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Sign in failed"));
  }
  return (await res.json()) as AuthTokenResponse;
}

export async function fetchCurrentUser(token: string): Promise<AuthUser> {
  const base = requireApiBaseUrl();
  const res = await fetch(`${base}/api/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Session check failed"));
  }
  return (await res.json()) as AuthUser;
}
