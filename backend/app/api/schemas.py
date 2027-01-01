from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.db.models import (
    ComplaintStatus,
    DietaryPreference,
    DiscountType,
    MealSlotType,
    OtpPurpose,
    SubscriptionPlan,
    UserRole,
    VerificationStatus,
)


class OtpRequestPayload(BaseModel):
    identifier: str = Field(min_length=4, max_length=255)
    purpose: OtpPurpose = OtpPurpose.REGISTER


class OtpRequestResponse(BaseModel):
    identifier: str
    purpose: OtpPurpose
    expires_in_seconds: int
    debug_otp: str | None = None


class OtpVerifyPayload(BaseModel):
    identifier: str = Field(min_length=4, max_length=255)
    purpose: OtpPurpose = OtpPurpose.REGISTER
    code: str = Field(min_length=4, max_length=10)


class OtpVerifyResponse(BaseModel):
    verified: bool


class RegisterPayload(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.CUSTOMER
    dietary_preference: DietaryPreference = DietaryPreference.VEG


class LoginPayload(BaseModel):
    identifier: str = Field(min_length=4, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str
    role: UserRole
    dietary_preference: DietaryPreference
    region_id: int | None
    is_verified: bool
    is_active: bool
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class CustomerSummaryResponse(BaseModel):
    user_id: int
    role: UserRole
    order_count: int
    active_subscription_count: int
    verified_visit_count: int
    favourite_count: int
    unread_notification_count: int


class OwnerSummaryResponse(BaseModel):
    user_id: int
    role: UserRole
    mess_count: int
    pending_proposal_count: int
    open_complaint_count: int


class AdminSummaryResponse(BaseModel):
    user_id: int
    role: UserRole
    region_id: int | None
    region_name: str | None
    radius_km: float | None
    mess_count: int
    open_complaint_count: int


class LocalityResponse(BaseModel):
    name: str
    lat: float
    lng: float


class CoordinatesResponse(BaseModel):
    lat: float
    lng: float


class CouponResponse(BaseModel):
    code: str
    title: str
    discount_type: str
    discount_value: float
    max_discount_cap: float | None = None
    min_order_value: float
    applicable_categories: list[str]
    expires_at: str
    usage_count: int
    usage_limit: int
    is_active: bool


class RejectedCouponResponse(BaseModel):
    code: str
    reason: str


class EffectivePriceResponse(BaseModel):
    original_price: float
    discount_amount: float
    fee_amount: float
    final_price: float
    applied_coupon: CouponResponse | None = None
    rejected_coupons: list[RejectedCouponResponse]


class RatingBreakdownResponse(BaseModel):
    overall: float
    review_count: int
    taste: float
    hygiene: float
    quantity: float
    affordability: float


class MealSlotResponse(BaseModel):
    label: str
    time_window: str
    items: list[str]
    quantity_note: str


class WeeklyMenuDayResponse(BaseModel):
    day_key: str
    day_short: str
    date_label: str
    dietary: str
    lunch: MealSlotResponse
    dinner: MealSlotResponse


class DiscoveredMessResponse(BaseModel):
    id: str
    mess_id: int
    slug: str
    name: str
    locality: str
    address: str
    distance_meters: int
    distance_km: float
    is_open: bool
    is_verified: bool
    closes_at: str
    timings: str
    meal_plan: str
    phone: str
    coordinates: CoordinatesResponse
    categories: list[str]
    dietary: str
    tags: list[str]
    about: str
    hero_images: list[str]
    thumbnail: str
    menu_image: str
    signature_thali_id: int
    signature_thali_name: str
    thali_items: list[str]
    original_price: float
    effective_price: float
    verified_item_count: int
    order_count: int
    visit_count: int
    best_value_score: float
    ratings: RatingBreakdownResponse
    coupons: list[CouponResponse]
    pricing: EffectivePriceResponse
    weekly_menu: list[WeeklyMenuDayResponse]


class OrderCreatePayload(BaseModel):
    mess_id: str | int
    thali_id: int | None = None
    coupon_code: str | None = Field(default=None, max_length=40)


class OrderRepeatPayload(BaseModel):
    coupon_code: str | None = Field(default=None, max_length=40)


class OrderResponse(BaseModel):
    id: int
    customer_id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    thali_id: int
    thali_name: str
    coupon_code: str | None = None
    original_price: float
    discount_amount: float
    fee_amount: float
    final_price: float
    status: str
    payment_status: str
    created_at: datetime


class SubscriptionCreatePayload(BaseModel):
    mess_id: str | int
    thali_id: int | None = None
    plan_type: SubscriptionPlan
    start_date: date | None = None


class SubscriptionResponse(BaseModel):
    id: int
    customer_id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    thali_id: int
    thali_name: str
    plan_type: str
    status: str
    start_date: date
    end_date: date
    price_per_cycle: float
    created_at: datetime


class QrTokenResponse(BaseModel):
    token: str
    mess_id: int
    mess_slug: str
    mess_name: str
    expires_at: datetime
    expires_in_seconds: int


class VisitVerifyPayload(BaseModel):
    mess_id: str | int
    token: str = Field(min_length=8, max_length=512)


class VerifiedVisitResponse(BaseModel):
    id: int
    customer_id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    verified_at: datetime
    mess_visit_count: int = 0


class ReviewCreatePayload(BaseModel):
    taste: int = Field(ge=1, le=5)
    hygiene: int = Field(ge=1, le=5)
    quantity: int = Field(ge=1, le=5)
    affordability: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class ReviewEligibilityResponse(BaseModel):
    can_review: bool
    already_reviewed: bool
    has_completed_order: bool
    has_verified_visit: bool
    verified_via: str | None = None
    reason: str | None = None


class VerifiedReviewResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    mess_id: int
    mess_slug: str
    order_id: int | None = None
    visit_id: int | None = None
    verified_via: str
    taste: int
    hygiene: int
    quantity: int
    affordability: int
    overall: float
    comment: str
    created_at: datetime


class MessReviewsResponse(BaseModel):
    mess_id: int
    mess_slug: str
    overall: float
    review_count: int
    taste: float
    hygiene: float
    quantity: float
    affordability: float
    reviews: list[VerifiedReviewResponse]


class FavouriteToggleResponse(BaseModel):
    mess_id: int
    mess_slug: str
    is_favourite: bool


class FavouriteItemResponse(BaseModel):
    mess_id: int
    mess_slug: str
    mess_name: str
    locality: str
    created_at: datetime


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    notification_type: str
    title: str
    body: str
    is_read: bool
    created_at: datetime


class NotificationsListResponse(BaseModel):
    unread_count: int
    items: list[NotificationResponse]


class MarkAllReadResponse(BaseModel):
    updated_count: int


class ComplaintCreatePayload(BaseModel):
    mess_id: str | int
    category: str = Field(min_length=2, max_length=60)
    description: str = Field(min_length=10, max_length=2000)


class ComplaintResponse(BaseModel):
    id: int
    customer_id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    category: str
    description: str
    status: str
    owner_response: str | None = None
    admin_notes: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None


# ----------------------------------------------------------------------
# Mess Owner Portal & AI Command Assistant (#5)
# ----------------------------------------------------------------------


class OwnerMessResponse(BaseModel):
    id: int
    slug: str
    name: str
    locality: str
    address: str
    timings: str
    closes_at: str
    is_open: bool
    is_verified: bool
    verification_status: str
    pending_proposal_count: int
    open_complaint_count: int
    low_stock_count: int


class OwnerAITextCommandPayload(BaseModel):
    mess_id: int
    text: str = Field(min_length=1, max_length=2000)


class ProposalResponse(BaseModel):
    id: int
    mess_id: int
    mess_name: str
    owner_id: int
    source_type: str
    raw_command: str
    detected_action: str
    payload_json: dict[str, Any]
    before_state_json: dict[str, Any]
    after_state_json: dict[str, Any]
    uncertainty_flags_json: list[str]
    status: str
    created_at: str
    reviewed_at: str | None = None


class OwnerAICommandResponse(BaseModel):
    source_type: str
    raw_command: str
    extracted_text: str
    language: str
    detected_action: str
    is_mutation: bool
    confidence: float
    provider: str
    uncertainty_flags: list[str]
    proposal: ProposalResponse | None = None
    answer: str | None = None
    analytics_snapshot: dict[str, Any] | None = None


class ProposalApprovePayload(BaseModel):
    edited_payload: dict[str, Any] | None = None


class ProposalRejectPayload(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AuditLogResponse(BaseModel):
    id: int
    actor_id: int
    actor_name: str
    mess_id: int | None = None
    mess_name: str | None = None
    action: str
    entity_type: str
    entity_id: str
    before_state_json: dict[str, Any]
    after_state_json: dict[str, Any]
    created_at: str


class ProposalApproveResponse(BaseModel):
    proposal: ProposalResponse
    audit_log: AuditLogResponse
    notifications_sent: int


class ProposalRejectResponse(BaseModel):
    proposal: ProposalResponse
    audit_log: AuditLogResponse


class MessClosurePayload(BaseModel):
    is_open: bool
    reason: str | None = Field(default=None, max_length=300)


class MessClosureResponse(BaseModel):
    mess_id: int
    name: str
    is_open: bool
    reason: str | None = None


class OwnerMenuItemCreatePayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    dietary_preference: DietaryPreference = DietaryPreference.VEG
    quantity_note: str | None = Field(default=None, max_length=120)
    is_available: bool = True


class OwnerMenuItemUpdatePayload(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    dietary_preference: DietaryPreference | None = None
    quantity_note: str | None = Field(default=None, max_length=120)
    is_available: bool | None = None


class OwnerMenuItemResponse(BaseModel):
    id: int
    mess_id: int
    name: str
    dietary_preference: str
    quantity_note: str | None = None
    is_available: bool


class OwnerThaliCreatePayload(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    dietary_preference: DietaryPreference = DietaryPreference.VEG
    original_price: Decimal = Field(gt=0)
    description: str | None = Field(default=None, max_length=1000)
    is_available: bool = True
    is_signature: bool = False


class OwnerThaliUpdatePayload(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    dietary_preference: DietaryPreference | None = None
    original_price: Decimal | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=1000)
    is_available: bool | None = None
    is_signature: bool | None = None


class OwnerThaliResponse(BaseModel):
    id: int
    mess_id: int
    name: str
    dietary_preference: str
    original_price: float
    description: str | None = None
    is_available: bool
    is_signature: bool


class OwnerWeeklyMenuUpsertPayload(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    meal_slot: MealSlotType
    time_window: str = Field(min_length=2, max_length=60)
    dietary_preference: DietaryPreference = DietaryPreference.VEG
    items_summary: list[str] = Field(min_length=1)
    thali_id: int | None = None
    quantity_note: str | None = Field(default=None, max_length=200)


class OwnerWeeklyMenuResponse(BaseModel):
    id: int
    mess_id: int
    thali_id: int | None = None
    day_of_week: int
    meal_slot: str
    time_window: str
    dietary_preference: str
    items_summary: list[str]
    quantity_note: str | None = None


class OwnerCouponCreatePayload(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    title: str = Field(min_length=2, max_length=160)
    discount_type: DiscountType
    discount_value: Decimal = Field(gt=0)
    min_order_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    max_discount_cap: Decimal | None = Field(default=None, gt=0)
    applicable_categories: list[str] = Field(default_factory=list)
    expires_at: datetime | None = None
    usage_limit: int = Field(default=100, ge=1)
    per_customer_limit: int = Field(default=1, ge=1)
    is_active: bool = True


class OwnerCouponUpdatePayload(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    is_active: bool | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    expires_at: datetime | None = None


class OwnerCouponResponse(BaseModel):
    id: int
    mess_id: int
    code: str
    title: str
    discount_type: str
    discount_value: float
    max_discount_cap: float | None = None
    min_order_value: float
    applicable_categories: list[str]
    starts_at: str | None = None
    expires_at: str
    usage_count: int
    usage_limit: int
    per_customer_limit: int
    is_active: bool


class InventoryItemCreatePayload(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: float = Field(ge=0)
    unit: str = Field(min_length=1, max_length=32)
    reorder_threshold: float = Field(default=0.0, ge=0)


class InventoryItemUpdatePayload(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    quantity: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, min_length=1, max_length=32)
    reorder_threshold: float | None = Field(default=None, ge=0)


class InventoryItemResponse(BaseModel):
    id: int
    mess_id: int
    name: str
    quantity: float
    unit: str
    reorder_threshold: float
    is_low_stock: bool
    updated_at: str


class InventoryListResponse(BaseModel):
    items: list[InventoryItemResponse]
    low_stock_count: int


class DailyExpenseCreatePayload(BaseModel):
    category: str = Field(min_length=2, max_length=80)
    amount: Decimal = Field(gt=0)
    expense_date: date | None = None
    note: str | None = Field(default=None, max_length=255)


class DailyExpenseResponse(BaseModel):
    id: int
    mess_id: int
    category: str
    amount: float
    note: str | None = None
    expense_date: str
    created_at: str


class DailyExpenseListResponse(BaseModel):
    total_amount: float
    days: int
    items: list[DailyExpenseResponse]


class OwnerSubscriptionResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    mess_id: int
    thali_id: int
    thali_name: str
    plan_type: str
    status: str
    start_date: str
    end_date: str
    price_per_cycle: float
    created_at: str


class OwnerOrderResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    mess_id: int
    thali_id: int
    thali_name: str
    original_price: float
    discount_amount: float
    final_price: float
    status: str
    payment_status: str
    created_at: str


class OwnerComplaintResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    mess_id: int
    mess_name: str
    category: str
    description: str
    status: str
    owner_response: str | None = None
    admin_notes: str | None = None
    created_at: str
    resolved_at: str | None = None


class OwnerComplaintRespondPayload(BaseModel):
    owner_response: str = Field(min_length=2, max_length=2000)
    status: ComplaintStatus | None = None


class AnalyticsThaliRow(BaseModel):
    thali_id: int
    name: str
    order_count: int
    revenue: float
    original_price: float
    is_available: bool


class AnalyticsDailyPoint(BaseModel):
    date: str
    label: str
    revenue: float
    orders: int
    expenses: float


class AnalyticsComplaintStatusPoint(BaseModel):
    status: str
    count: int


class AnalyticsRatingAxes(BaseModel):
    taste: float
    hygiene: float
    quantity: float
    affordability: float


class OwnerAnalyticsResponse(BaseModel):
    mess_id: int | None = None
    scope_name: str
    today_revenue: float
    weekly_revenue: float
    monthly_revenue: float
    total_orders: int
    completed_orders: int
    cancelled_orders: int
    most_ordered_thali: AnalyticsThaliRow | None = None
    least_ordered_thali: AnalyticsThaliRow | None = None
    thali_breakdown: list[AnalyticsThaliRow]
    coupon_redemptions_count: int
    coupon_discount_total: float
    average_rating: float
    review_count: int
    rating_axes: AnalyticsRatingAxes
    active_subscriptions_count: int
    subscription_revenue_estimate: float
    total_complaints: int
    open_complaints: int
    resolved_complaints: int
    total_expenses_30d: float
    net_estimated_margin_30d: float
    low_stock_count: int
    pending_proposals_count: int
    daily_revenue_series: list[AnalyticsDailyPoint]
    complaint_status_series: list[AnalyticsComplaintStatusPoint]


# ----------------------------------------------------------------------
# Regional Admin Portal (#6)
# ----------------------------------------------------------------------


class AdminRegionConfigResponse(BaseModel):
    id: int
    name: str
    center_lat: float
    center_lng: float
    radius_km: float
    is_active: bool


class AdminRegionUpdatePayload(BaseModel):
    radius_km: float = Field(ge=0.5, le=100.0)


class AdminFoodKPIs(BaseModel):
    total_thalis: int
    available_thalis: int
    veg_thali_count: int
    non_veg_thali_count: int
    jain_thali_count: int
    avg_original_price: float
    avg_effective_price: float
    affordable_thali_count: int
    verified_5_plus_item_thali_count: int
    avg_verified_items_per_thali: float


class AdminBusinessKPIs(BaseModel):
    total_messes: int
    active_messes: int
    open_messes: int
    inactive_messes: int
    verified_messes: int
    pending_verification_messes: int
    rejected_messes: int
    total_orders: int
    completed_orders: int
    cancelled_orders: int
    total_gmv: float
    active_subscriptions: int
    total_expenses_30d: float


class AdminOfferKPIs(BaseModel):
    total_coupons: int
    active_coupons: int
    expired_or_exhausted_coupons: int
    total_coupon_redemptions: int
    total_discount_given: float
    avg_discount_per_redemption: float
    messes_with_active_offers: int


class AdminActivityKPIs(BaseModel):
    orders_last_7d: int
    orders_last_30d: int
    verified_visits_total: int
    verified_visits_last_30d: int
    active_customers_30d: int
    active_favourites_count: int
    pending_change_proposals: int


class AdminComplaintCategorySummary(BaseModel):
    category: str
    total_count: int
    open_count: int
    resolved_count: int


class AdminQualityKPIs(BaseModel):
    total_verified_reviews: int
    avg_overall_rating: float
    avg_taste: float
    avg_hygiene: float
    avg_quantity: float
    avg_affordability: float
    total_complaints: int
    open_complaints: int
    investigating_complaints: int
    resolved_complaints: int
    dismissed_complaints: int
    complaint_resolution_rate: float
    complaints_by_category: list[AdminComplaintCategorySummary]


class AdminKPIsResponse(BaseModel):
    region: AdminRegionConfigResponse
    food: AdminFoodKPIs
    business: AdminBusinessKPIs
    offer: AdminOfferKPIs
    activity: AdminActivityKPIs
    quality: AdminQualityKPIs


class AdminMessResponse(BaseModel):
    id: int
    slug: str
    name: str
    locality: str
    address: str
    lat: float
    lng: float
    distance_km: float
    owner_id: int
    owner_name: str
    owner_email: str
    phone: str
    is_open: bool
    is_verified: bool
    verification_status: VerificationStatus
    thali_count: int
    veg_thali_count: int
    affordable_veg_thali_count: int
    lowest_original_price: float | None = None
    lowest_effective_price: float | None = None
    active_coupon_count: int
    avg_rating: float
    review_count: int
    order_count: int
    visit_count: int
    open_complaint_count: int
    created_at: str


class AdminMessVerifyPayload(BaseModel):
    status: Literal["approved", "rejected"]
    notes: str | None = Field(default=None, max_length=500)


class AdminMessVerifyResponse(BaseModel):
    mess_id: int
    name: str
    verification_status: str
    is_verified: bool
    notes: str | None = None
    updated_at: str


class AdminMapMessPoint(AdminMessResponse):
    demand_score: int
    is_highly_rated: bool
    is_affordable: bool
    has_active_offer: bool


class AdminAffordableZone(BaseModel):
    locality: str
    lat: float
    lng: float
    mess_count: int
    active_mess_count: int
    avg_effective_price: float


class AdminDemandDensityPoint(BaseModel):
    locality: str
    lat: float
    lng: float
    mess_count: int
    order_count: int
    visit_count: int
    demand_score: int
    demand_intensity: float


class AdminUnderservedArea(BaseModel):
    locality: str
    lat: float
    lng: float
    active_mess_count: int
    affordable_veg_thali_count: int
    demand_count: int
    severity: Literal["high", "medium", "low"]
    reason: str


class AdminMapResponse(BaseModel):
    region: AdminRegionConfigResponse
    messes: list[AdminMapMessPoint]
    affordable_zones: list[AdminAffordableZone]
    demand_density: list[AdminDemandDensityPoint]
    underserved_areas: list[AdminUnderservedArea]


class AdminPricingThaliRow(BaseModel):
    thali_id: int
    thali_name: str
    mess_id: int
    mess_name: str
    locality: str
    dietary_preference: DietaryPreference
    original_price: float
    effective_price: float
    discount_amount: float
    applied_coupon_code: str | None = None
    rejected_coupon_count: int
    verified_item_count: int
    is_available: bool
    is_affordable: bool


class AdminPricingCouponRow(BaseModel):
    id: int
    mess_id: int
    mess_name: str
    code: str
    title: str
    discount_type: DiscountType
    discount_value: float
    max_discount_cap: float | None = None
    min_order_value: float
    usage_count: int
    usage_limit: int
    per_customer_limit: int
    utilization_pct: float
    expires_at: str
    is_active: bool
    is_eligible_now: bool
    status_flag: Literal[
        "active", "near_limit", "exhausted", "expired", "inactive", "high_discount"
    ]


class AdminPriceChangeRow(BaseModel):
    audit_log_id: int
    mess_id: int | None = None
    mess_name: str
    thali_name: str
    old_price: float
    new_price: float
    change_pct: float
    action: str
    created_at: str


class AdminPricingMonitorResponse(BaseModel):
    region: AdminRegionConfigResponse
    thalis: list[AdminPricingThaliRow]
    coupons: list[AdminPricingCouponRow]
    recent_price_changes: list[AdminPriceChangeRow]


class AdminComplaintResponse(BaseModel):
    id: int
    mess_id: int
    mess_name: str
    mess_locality: str
    customer_id: int
    customer_name: str
    category: str
    description: str
    status: ComplaintStatus
    owner_response: str | None = None
    admin_notes: str | None = None
    created_at: str
    resolved_at: str | None = None


class AdminComplaintUpdatePayload(BaseModel):
    status: ComplaintStatus
    admin_notes: str | None = Field(default=None, max_length=1000)


class AdminBroadcastPayload(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    body: str = Field(min_length=2, max_length=2000)
    notification_type: str = Field(default="admin_broadcast", max_length=60)
    owner_ids: list[int] | None = None
    verified_only: bool = False


class AdminBroadcastResponse(BaseModel):
    recipients_count: int
    notified_owner_ids: list[int]
    notification_type: str
    title: str
    created_at: str


class AdminAnomalyItem(BaseModel):
    id: str
    alert_type: Literal[
        "price_spike",
        "price_drop",
        "review_burst",
        "duplicate_review",
        "coupon_abuse",
        "complaint_cluster",
    ]
    severity: Literal["high", "medium", "low"]
    mess_id: int
    mess_name: str
    category: str
    title: str
    description: str
    detected_at: str
    evidence: dict[str, Any]


class AdminAnomalySummary(BaseModel):
    total: int
    high: int
    medium: int
    low: int
    by_type: dict[str, int]


class AdminAnomaliesResponse(BaseModel):
    region: AdminRegionConfigResponse
    summary: AdminAnomalySummary
    anomalies: list[AdminAnomalyItem]
    complaint_categories: list[AdminComplaintCategorySummary]


# ----------------------------------------------------------------------
# n8n Chatbot Data & Tool API (#9)
# ----------------------------------------------------------------------


class ChatbotCouponSummaryResponse(BaseModel):
    code: str
    title: str
    discount_type: str
    discount_value: float
    max_discount_cap: float | None = None
    min_order_value: float
    expires_at: str


class ChatbotDiscoveryMessResponse(BaseModel):
    id: str
    mess_id: int
    slug: str
    name: str
    locality: str
    distance_km: float
    is_open: bool
    is_verified: bool
    dietary: str
    signature_thali_name: str
    thali_items: list[str]
    verified_item_count: int
    original_price: float
    effective_price: float
    discount_amount: float
    applied_coupon: ChatbotCouponSummaryResponse | None = None
    rejected_coupons: list[RejectedCouponResponse]
    rating: float
    review_count: int
    best_value_score: float


class ChatbotDiscoverFiltersResponse(BaseModel):
    q: str | None = None
    locality: str | None = None
    lat: float | None = None
    lng: float | None = None
    dietary: str | None = None
    radius_km: float | None = None
    max_price: float | None = None
    min_items: int | None = None
    open_only: bool
    sort_by: str
    limit: int


class ChatbotDiscoverResponse(BaseModel):
    count: int
    filters: ChatbotDiscoverFiltersResponse
    messes: list[ChatbotDiscoveryMessResponse]


class ChatbotMenuItemDetailResponse(BaseModel):
    name: str
    quantity_spec: str | None = None
    dietary: str


class ChatbotThaliDetailResponse(BaseModel):
    thali_id: int
    name: str
    dietary: str
    is_signature: bool
    items: list[ChatbotMenuItemDetailResponse]
    verified_item_count: int
    original_price: float
    effective_price: float
    discount_amount: float
    applied_coupon: ChatbotCouponSummaryResponse | None = None
    rejected_coupons: list[RejectedCouponResponse]


class ChatbotMessDetailResponse(ChatbotDiscoveryMessResponse):
    address: str
    phone: str
    timings: str
    closes_at: str
    meal_plan: str
    ratings: RatingBreakdownResponse
    thalis: list[ChatbotThaliDetailResponse]
    weekly_menu: list[WeeklyMenuDayResponse]


class ChatbotOrderSummaryResponse(BaseModel):
    id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    thali_name: str
    original_price: float
    discount_amount: float
    effective_price: float
    applied_coupon: str | None = None
    status: str
    payment_status: str
    created_at: datetime


class ChatbotSubscriptionSummaryResponse(BaseModel):
    id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    thali_name: str
    plan_type: str
    status: str
    start_date: date
    end_date: date
    price_per_cycle: float


class ChatbotVerifiedVisitSummaryResponse(BaseModel):
    id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    verified_at: datetime


class ChatbotComplaintSummaryResponse(BaseModel):
    id: int
    mess_id: int
    mess_slug: str
    mess_name: str
    category: str
    description: str
    status: str
    owner_response: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None


class ChatbotCustomerActivityResponse(BaseModel):
    customer_id: int
    active_orders: list[ChatbotOrderSummaryResponse]
    past_orders: list[ChatbotOrderSummaryResponse]
    subscriptions: list[ChatbotSubscriptionSummaryResponse]
    verified_visits: list[ChatbotVerifiedVisitSummaryResponse]
    complaints: list[ChatbotComplaintSummaryResponse]


class ChatbotMessagePayload(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(default=None, min_length=1, max_length=128)
    locality: str | None = Field(default=None, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    mess_id: int | None = Field(default=None, ge=1)

    @field_validator("message")
    @classmethod
    def validate_message_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be empty")
        return stripped

    @field_validator("session_id", "locality")
    @classmethod
    def strip_optional_text_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank")
        return stripped


class ChatbotCouponBadgeResponse(BaseModel):
    code: str
    title: str | None = None
    discount_type: str | None = None
    discount_value: float | None = None


class ChatbotSuggestedMessResponse(BaseModel):
    id: int | None = None
    slug: str | None = None
    name: str
    effective_price: float | None = None
    original_price: float | None = None
    applied_coupon: ChatbotCouponBadgeResponse | None = None
    distance_km: float | None = None
    is_open: bool | None = None
    locality: str | None = None
    rating: float | None = None
    dietary: str | None = None
    monthly_price: float | None = None
    address: str | None = None
    contact: str | None = None
    opening_time: str | None = None
    closing_time: str | None = None
    signature_thali_name: str | None = None
    verified_item_count: int | None = None


class ChatbotMessageResponse(BaseModel):
    session_id: str
    reply: str
    suggested_messes: list[ChatbotSuggestedMessResponse] = Field(default_factory=list)
    quick_replies: list[str] = Field(default_factory=list)
    source: Literal["n8n", "local_fallback"]
    response_type: str | None = None
    is_mock_data: bool = False
    proposal: ProposalResponse | None = None
