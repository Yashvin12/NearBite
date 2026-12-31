from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import DietaryPreference, OtpPurpose, SubscriptionPlan, UserRole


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
