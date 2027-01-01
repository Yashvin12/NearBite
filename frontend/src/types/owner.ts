export type ProposalSourceType = "text" | "voice" | "ocr";
export type ProposalStatus = "pending" | "approved" | "rejected";
export type DietaryPref = "veg" | "non-veg" | "jain";
export type DiscountType = "flat" | "percent";
export type OwnerComplaintStatus = "open" | "investigating" | "resolved" | "dismissed";

export interface OwnerMess {
  id: number;
  slug: string;
  name: string;
  locality: string;
  address: string;
  timings: string;
  closes_at: string;
  is_open: boolean;
  is_verified: boolean;
  verification_status: string;
  pending_proposal_count: number;
  open_complaint_count: number;
  low_stock_count: number;
}

export interface ProposalRecord {
  id: number;
  mess_id: number;
  mess_name: string;
  owner_id: number;
  source_type: ProposalSourceType;
  raw_command: string;
  detected_action: string;
  payload_json: Record<string, unknown>;
  before_state_json: Record<string, unknown>;
  after_state_json: Record<string, unknown>;
  uncertainty_flags_json: string[];
  status: ProposalStatus;
  created_at: string;
  reviewed_at: string | null;
}

export interface AICommandResponse {
  source_type: ProposalSourceType;
  raw_command: string;
  extracted_text: string;
  language: string;
  detected_action: string;
  is_mutation: boolean;
  confidence: number;
  provider: string;
  uncertainty_flags: string[];
  proposal: ProposalRecord | null;
  answer: string | null;
  analytics_snapshot: Record<string, unknown> | null;
}

export interface AuditLogRecord {
  id: number;
  actor_id: number;
  actor_name: string;
  mess_id: number | null;
  mess_name: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  before_state_json: Record<string, unknown>;
  after_state_json: Record<string, unknown>;
  created_at: string;
}

export interface ProposalApproveResult {
  proposal: ProposalRecord;
  audit_log: AuditLogRecord;
  notifications_sent: number;
}

export interface ProposalRejectResult {
  proposal: ProposalRecord;
  audit_log: AuditLogRecord;
}

export interface OwnerMenuItem {
  id: number;
  mess_id: number;
  name: string;
  dietary_preference: DietaryPref;
  quantity_note: string | null;
  is_available: boolean;
}

export interface OwnerThali {
  id: number;
  mess_id: number;
  name: string;
  dietary_preference: DietaryPref;
  original_price: number;
  description: string | null;
  is_available: boolean;
  is_signature: boolean;
}

export interface OwnerCoupon {
  id: number;
  mess_id: number;
  code: string;
  title: string;
  discount_type: DiscountType;
  discount_value: number;
  max_discount_cap: number | null;
  min_order_value: number;
  applicable_categories: string[];
  starts_at: string | null;
  expires_at: string;
  usage_count: number;
  usage_limit: number;
  per_customer_limit: number;
  is_active: boolean;
}

export interface InventoryItemRecord {
  id: number;
  mess_id: number;
  name: string;
  quantity: number;
  unit: string;
  reorder_threshold: number;
  is_low_stock: boolean;
  updated_at: string;
}

export interface InventoryListResult {
  items: InventoryItemRecord[];
  low_stock_count: number;
}

export interface DailyExpenseRecord {
  id: number;
  mess_id: number;
  category: string;
  amount: number;
  note: string | null;
  expense_date: string;
  created_at: string;
}

export interface DailyExpenseListResult {
  total_amount: number;
  days: number;
  items: DailyExpenseRecord[];
}

export interface OwnerSubscriptionRecord {
  id: number;
  customer_id: number;
  customer_name: string;
  mess_id: number;
  thali_id: number;
  thali_name: string;
  plan_type: string;
  status: string;
  start_date: string;
  end_date: string;
  price_per_cycle: number;
  created_at: string;
}

export interface OwnerOrderRecord {
  id: number;
  customer_id: number;
  customer_name: string;
  mess_id: number;
  thali_id: number;
  thali_name: string;
  original_price: number;
  discount_amount: number;
  final_price: number;
  status: string;
  payment_status: string;
  created_at: string;
}

export interface OwnerComplaintRecord {
  id: number;
  customer_id: number;
  customer_name: string;
  mess_id: number;
  mess_name: string;
  category: string;
  description: string;
  status: OwnerComplaintStatus;
  owner_response: string | null;
  admin_notes: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface AnalyticsThaliRow {
  thali_id: number;
  name: string;
  order_count: number;
  revenue: number;
  original_price: number;
  is_available: boolean;
}

export interface AnalyticsDailyPoint {
  date: string;
  label: string;
  revenue: number;
  orders: number;
  expenses: number;
}

export interface OwnerAnalytics {
  mess_id: number | null;
  scope_name: string;
  today_revenue: number;
  weekly_revenue: number;
  monthly_revenue: number;
  total_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  most_ordered_thali: AnalyticsThaliRow | null;
  least_ordered_thali: AnalyticsThaliRow | null;
  thali_breakdown: AnalyticsThaliRow[];
  coupon_redemptions_count: number;
  coupon_discount_total: number;
  average_rating: number;
  review_count: number;
  rating_axes: {
    taste: number;
    hygiene: number;
    quantity: number;
    affordability: number;
  };
  active_subscriptions_count: number;
  subscription_revenue_estimate: number;
  total_complaints: number;
  open_complaints: number;
  resolved_complaints: number;
  total_expenses_30d: number;
  net_estimated_margin_30d: number;
  low_stock_count: number;
  pending_proposals_count: number;
  daily_revenue_series: AnalyticsDailyPoint[];
  complaint_status_series: { status: string; count: number }[];
}
