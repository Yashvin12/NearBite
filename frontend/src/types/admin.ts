export type VerificationStatus = "pending" | "approved" | "rejected";
export type AdminComplaintStatus = "open" | "investigating" | "resolved" | "dismissed";
export type AnomalySeverity = "high" | "medium" | "low";

export interface AdminRegionConfig {
  id: number;
  name: string;
  center_lat: number;
  center_lng: number;
  radius_km: number;
  is_active: boolean;
}

export interface AdminFoodKPIs {
  total_thalis: number;
  available_thalis: number;
  veg_thali_count: number;
  non_veg_thali_count: number;
  jain_thali_count: number;
  avg_original_price: number;
  avg_effective_price: number;
  affordable_thali_count: number;
  verified_5_plus_item_thali_count: number;
  avg_verified_items_per_thali: number;
}

export interface AdminBusinessKPIs {
  total_messes: number;
  active_messes: number;
  open_messes: number;
  inactive_messes: number;
  verified_messes: number;
  pending_verification_messes: number;
  rejected_messes: number;
  total_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  total_gmv: number;
  active_subscriptions: number;
  total_expenses_30d: number;
}

export interface AdminOfferKPIs {
  total_coupons: number;
  active_coupons: number;
  expired_or_exhausted_coupons: number;
  total_coupon_redemptions: number;
  total_discount_given: number;
  avg_discount_per_redemption: number;
  messes_with_active_offers: number;
}

export interface AdminActivityKPIs {
  orders_last_7d: number;
  orders_last_30d: number;
  verified_visits_total: number;
  verified_visits_last_30d: number;
  active_customers_30d: number;
  active_favourites_count: number;
  pending_change_proposals: number;
}

export interface AdminComplaintCategorySummary {
  category: string;
  total_count: number;
  open_count: number;
  resolved_count: number;
}

export interface AdminQualityKPIs {
  total_verified_reviews: number;
  avg_overall_rating: number;
  avg_taste: number;
  avg_hygiene: number;
  avg_quantity: number;
  avg_affordability: number;
  total_complaints: number;
  open_complaints: number;
  investigating_complaints: number;
  resolved_complaints: number;
  dismissed_complaints: number;
  complaint_resolution_rate: number;
  complaints_by_category: AdminComplaintCategorySummary[];
}

export interface AdminKPIs {
  region: AdminRegionConfig;
  food: AdminFoodKPIs;
  business: AdminBusinessKPIs;
  offer: AdminOfferKPIs;
  activity: AdminActivityKPIs;
  quality: AdminQualityKPIs;
}

export interface AdminMessRecord {
  id: number;
  slug: string;
  name: string;
  locality: string;
  address: string;
  lat: number;
  lng: number;
  distance_km: number;
  owner_id: number;
  owner_name: string;
  owner_email: string;
  phone: string;
  is_open: boolean;
  is_verified: boolean;
  verification_status: VerificationStatus;
  thali_count: number;
  veg_thali_count: number;
  affordable_veg_thali_count: number;
  lowest_original_price: number | null;
  lowest_effective_price: number | null;
  active_coupon_count: number;
  avg_rating: number;
  review_count: number;
  order_count: number;
  visit_count: number;
  open_complaint_count: number;
  created_at: string;
}

export interface AdminMessVerifyResult {
  mess_id: number;
  name: string;
  verification_status: VerificationStatus;
  is_verified: boolean;
  notes: string | null;
  updated_at: string;
}

export interface AdminMapMessPoint extends AdminMessRecord {
  demand_score: number;
  is_highly_rated: boolean;
  is_affordable: boolean;
  has_active_offer: boolean;
}

export interface AdminAffordableZone {
  locality: string;
  lat: number;
  lng: number;
  mess_count: number;
  active_mess_count: number;
  avg_effective_price: number;
}

export interface AdminDemandDensityPoint {
  locality: string;
  lat: number;
  lng: number;
  mess_count: number;
  order_count: number;
  visit_count: number;
  demand_score: number;
  demand_intensity: number;
}

export interface AdminUnderservedArea {
  locality: string;
  lat: number;
  lng: number;
  active_mess_count: number;
  affordable_veg_thali_count: number;
  demand_count: number;
  severity: AnomalySeverity;
  reason: string;
}

export interface AdminMapData {
  region: AdminRegionConfig;
  messes: AdminMapMessPoint[];
  affordable_zones: AdminAffordableZone[];
  demand_density: AdminDemandDensityPoint[];
  underserved_areas: AdminUnderservedArea[];
}

export interface AdminPricingThaliRow {
  thali_id: number;
  thali_name: string;
  mess_id: number;
  mess_name: string;
  locality: string;
  dietary_preference: string;
  original_price: number;
  effective_price: number;
  discount_amount: number;
  applied_coupon_code: string | null;
  rejected_coupon_count: number;
  verified_item_count: number;
  is_available: boolean;
  is_affordable: boolean;
}

export interface AdminPricingCouponRow {
  id: number;
  mess_id: number;
  mess_name: string;
  code: string;
  title: string;
  discount_type: string;
  discount_value: number;
  max_discount_cap: number | null;
  min_order_value: number;
  usage_count: number;
  usage_limit: number;
  per_customer_limit: number;
  utilization_pct: number;
  expires_at: string;
  is_active: boolean;
  is_eligible_now: boolean;
  status_flag: string;
}

export interface AdminPriceChangeRow {
  audit_log_id: number;
  mess_id: number | null;
  mess_name: string;
  thali_name: string;
  old_price: number;
  new_price: number;
  change_pct: number;
  action: string;
  created_at: string;
}

export interface AdminPricingMonitor {
  region: AdminRegionConfig;
  thalis: AdminPricingThaliRow[];
  coupons: AdminPricingCouponRow[];
  recent_price_changes: AdminPriceChangeRow[];
}

export interface AdminComplaintRecord {
  id: number;
  mess_id: number;
  mess_name: string;
  mess_locality: string;
  customer_id: number;
  customer_name: string;
  category: string;
  description: string;
  status: AdminComplaintStatus;
  owner_response: string | null;
  admin_notes: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface AdminBroadcastResult {
  recipients_count: number;
  notified_owner_ids: number[];
  notification_type: string;
  title: string;
  created_at: string;
}

export interface AdminAnomalyItem {
  id: string;
  alert_type: string;
  severity: AnomalySeverity;
  mess_id: number;
  mess_name: string;
  category: string;
  title: string;
  description: string;
  detected_at: string;
  evidence: Record<string, unknown>;
}

export interface AdminAnomaliesReport {
  region: AdminRegionConfig;
  summary: {
    total: number;
    high: number;
    medium: number;
    low: number;
    by_type: Record<string, number>;
  };
  anomalies: AdminAnomalyItem[];
  complaint_categories: AdminComplaintCategorySummary[];
}
