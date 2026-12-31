export type OrderStatus = "confirmed" | "preparing" | "completed" | "cancelled";
export type PaymentStatus = "pending" | "paid" | "refunded";
export type SubscriptionPlan = "weekly" | "monthly";
export type SubscriptionStatus = "active" | "paused" | "cancelled";
export type ComplaintStatus = "open" | "investigating" | "resolved" | "dismissed";

export type ComplaintCategory =
  | "hygiene"
  | "pricing"
  | "quantity"
  | "quality"
  | "service"
  | "other";

export interface OrderRecord {
  id: number;
  customer_id: number;
  mess_id: number;
  mess_slug: string;
  mess_name: string;
  thali_id: number;
  thali_name: string;
  coupon_code: string | null;
  original_price: number;
  discount_amount: number;
  fee_amount: number;
  final_price: number;
  status: OrderStatus;
  payment_status: PaymentStatus;
  created_at: string;
}

export interface SubscriptionRecord {
  id: number;
  customer_id: number;
  mess_id: number;
  mess_slug: string;
  mess_name: string;
  thali_id: number;
  thali_name: string;
  plan_type: SubscriptionPlan;
  status: SubscriptionStatus;
  start_date: string;
  end_date: string;
  price_per_cycle: number;
  created_at: string;
}

export interface QrTokenResult {
  token: string;
  mess_id: number;
  mess_slug: string;
  mess_name: string;
  expires_at: string;
  expires_in_seconds: number;
}

export interface VerifiedVisitRecord {
  id: number;
  customer_id: number;
  mess_id: number;
  mess_slug: string;
  mess_name: string;
  verified_at: string;
  mess_visit_count: number;
}

export interface ReviewEligibility {
  can_review: boolean;
  already_reviewed: boolean;
  has_completed_order: boolean;
  has_verified_visit: boolean;
  verified_via: "order" | "visit" | null;
  reason: string | null;
}

export interface VerifiedReviewRecord {
  id: number;
  customer_id: number;
  customer_name: string;
  mess_id: number;
  mess_slug: string;
  order_id: number | null;
  visit_id: number | null;
  verified_via: "order" | "visit";
  taste: number;
  hygiene: number;
  quantity: number;
  affordability: number;
  overall: number;
  comment: string;
  created_at: string;
}

export interface MessReviewsSummary {
  mess_id: number;
  mess_slug: string;
  overall: number;
  review_count: number;
  taste: number;
  hygiene: number;
  quantity: number;
  affordability: number;
  reviews: VerifiedReviewRecord[];
}

export interface FavouriteItem {
  mess_id: number;
  mess_slug: string;
  mess_name: string;
  locality: string;
  created_at: string;
}

export interface FavouriteToggleResult {
  mess_id: number;
  mess_slug: string;
  is_favourite: boolean;
}

export interface NotificationItem {
  id: number;
  user_id: number;
  notification_type: string;
  title: string;
  body: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationsPayload {
  unread_count: number;
  items: NotificationItem[];
}

export interface ComplaintRecord {
  id: number;
  customer_id: number;
  mess_id: number;
  mess_slug: string;
  mess_name: string;
  category: ComplaintCategory | string;
  description: string;
  status: ComplaintStatus;
  owner_response: string | null;
  admin_notes: string | null;
  created_at: string;
  resolved_at: string | null;
}
