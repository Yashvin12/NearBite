from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import DietaryPreference, OtpPurpose, UserRole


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
