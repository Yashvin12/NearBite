import type { DietaryPreference } from "@/types/nearbite";

export type UserRole = "customer" | "owner" | "admin";

export type OtpPurpose = "register" | "login" | "verify";

export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  role: UserRole;
  dietary_preference: DietaryPreference;
  region_id: number | null;
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: "bearer";
  user: AuthUser;
}

export interface OtpRequestResponse {
  identifier: string;
  purpose: OtpPurpose;
  expires_in_seconds: number;
  debug_otp?: string | null;
}

export interface RegisterInput {
  full_name: string;
  email: string;
  phone: string;
  password: string;
  role: "customer" | "owner";
  dietary_preference: DietaryPreference;
}

export interface OwnerSummary {
  user_id: number;
  role: UserRole;
  mess_count: number;
  pending_proposal_count: number;
  open_complaint_count: number;
}

export interface AdminSummary {
  user_id: number;
  role: UserRole;
  region_id: number | null;
  region_name: string | null;
  radius_km: number | null;
  mess_count: number;
  open_complaint_count: number;
}
