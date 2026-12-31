import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.db.base import Base


class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    OWNER = "owner"
    ADMIN = "admin"


class DietaryPreference(str, enum.Enum):
    VEG = "veg"
    NON_VEG = "non-veg"
    JAIN = "jain"


class DiscountType(str, enum.Enum):
    FLAT = "flat"
    PERCENT = "percent"


class MealSlotType(str, enum.Enum):
    LUNCH = "lunch"
    DINNER = "dinner"


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class OrderStatus(str, enum.Enum):
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    REFUNDED = "refunded"


class SubscriptionPlan(str, enum.Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class ComplaintStatus(str, enum.Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class ProposalSourceType(str, enum.Enum):
    TEXT = "text"
    VOICE = "voice"
    OCR = "ocr"


class ProposalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class OtpPurpose(str, enum.Enum):
    REGISTER = "register"
    LOGIN = "login"
    VERIFY = "verify"


def _str_enum(enum_cls: type[enum.Enum], name: str) -> SAEnum:
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        values_callable=lambda obj: [member.value for member in obj],
    )


class Region(Base):
    __tablename__ = "regions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lng: Mapped[float] = mapped_column(Float, nullable=False)
    radius_km: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    messes: Mapped[list["Mess"]] = relationship(back_populates="region")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(_str_enum(UserRole, "user_role"), default=UserRole.CUSTOMER, nullable=False)
    dietary_preference: Mapped[DietaryPreference] = mapped_column(
        _str_enum(DietaryPreference, "dietary_preference"),
        default=DietaryPreference.VEG,
        nullable=False,
    )
    region_id: Mapped[int | None] = mapped_column(ForeignKey("regions.id"), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    owned_messes: Mapped[list["Mess"]] = relationship(back_populates="owner")
    orders: Mapped[list["Order"]] = relationship(back_populates="customer")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="customer")
    verified_visits: Mapped[list["VerifiedVisit"]] = relationship(back_populates="customer")
    verified_reviews: Mapped[list["VerifiedReview"]] = relationship(back_populates="customer")
    favourites: Mapped[list["Favourite"]] = relationship(back_populates="customer")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user")


class OtpVerification(Base):
    __tablename__ = "otp_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    identifier: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    purpose: Mapped[OtpPurpose] = mapped_column(_str_enum(OtpPurpose, "otp_purpose"), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Mess(Base):
    __tablename__ = "messes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    region_id: Mapped[int] = mapped_column(ForeignKey("regions.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    locality: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    timings: Mapped[str] = mapped_column(String(160), nullable=False)
    closes_at: Mapped[str] = mapped_column(String(60), nullable=False)
    meal_plan: Mapped[str] = mapped_column(String(120), nullable=False)
    about: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    hero_images: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        _str_enum(VerificationStatus, "verification_status"),
        default=VerificationStatus.PENDING,
        nullable=False,
    )
    qr_token_secret: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    owner: Mapped["User"] = relationship(back_populates="owned_messes")
    region: Mapped["Region"] = relationship(back_populates="messes")
    menu_items: Mapped[list["MenuItem"]] = relationship(back_populates="mess", cascade="all, delete-orphan")
    thalis: Mapped[list["Thali"]] = relationship(back_populates="mess", cascade="all, delete-orphan")
    weekly_menu_entries: Mapped[list["WeeklyMenuEntry"]] = relationship(back_populates="mess", cascade="all, delete-orphan")
    coupons: Mapped[list["Coupon"]] = relationship(back_populates="mess", cascade="all, delete-orphan")
    orders: Mapped[list["Order"]] = relationship(back_populates="mess")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="mess")
    verified_visits: Mapped[list["VerifiedVisit"]] = relationship(back_populates="mess")
    verified_reviews: Mapped[list["VerifiedReview"]] = relationship(back_populates="mess")
    complaints: Mapped[list["Complaint"]] = relationship(back_populates="mess")
    inventory_items: Mapped[list["InventoryItem"]] = relationship(back_populates="mess", cascade="all, delete-orphan")
    daily_expenses: Mapped[list["DailyExpense"]] = relationship(back_populates="mess", cascade="all, delete-orphan")
    change_proposals: Mapped[list["PendingChangeProposal"]] = relationship(back_populates="mess", cascade="all, delete-orphan")


class MenuItem(Base):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    dietary_preference: Mapped[DietaryPreference] = mapped_column(
        _str_enum(DietaryPreference, "menu_item_dietary"),
        default=DietaryPreference.VEG,
        nullable=False,
    )
    quantity_note: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    mess: Mapped["Mess"] = relationship(back_populates="menu_items")
    thali_links: Mapped[list["ThaliItem"]] = relationship(back_populates="menu_item")


class Thali(Base):
    __tablename__ = "thalis"
    __table_args__ = (
        CheckConstraint("original_price >= 0", name="ck_thalis_original_price_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    dietary_preference: Mapped[DietaryPreference] = mapped_column(
        _str_enum(DietaryPreference, "thali_dietary"),
        default=DietaryPreference.VEG,
        nullable=False,
    )
    original_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_signature: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    mess: Mapped["Mess"] = relationship(back_populates="thalis")
    items: Mapped[list["ThaliItem"]] = relationship(back_populates="thali", cascade="all, delete-orphan")


class ThaliItem(Base):
    __tablename__ = "thali_items"
    __table_args__ = (
        UniqueConstraint("thali_id", "menu_item_id", name="uq_thali_items_pair"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thali_id: Mapped[int] = mapped_column(ForeignKey("thalis.id"), index=True, nullable=False)
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"), index=True, nullable=False)
    quantity_spec: Mapped[str | None] = mapped_column(String(80), nullable=True)

    thali: Mapped["Thali"] = relationship(back_populates="items")
    menu_item: Mapped["MenuItem"] = relationship(back_populates="thali_links")


class WeeklyMenuEntry(Base):
    __tablename__ = "weekly_menu_entries"
    __table_args__ = (
        UniqueConstraint("mess_id", "day_of_week", "meal_slot", name="uq_weekly_menu_slot"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    thali_id: Mapped[int | None] = mapped_column(ForeignKey("thalis.id"), nullable=True)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    meal_slot: Mapped[MealSlotType] = mapped_column(_str_enum(MealSlotType, "meal_slot"), nullable=False)
    time_window: Mapped[str] = mapped_column(String(60), nullable=False)
    dietary_preference: Mapped[DietaryPreference] = mapped_column(
        _str_enum(DietaryPreference, "weekly_menu_dietary"),
        default=DietaryPreference.VEG,
        nullable=False,
    )
    items_summary: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    quantity_note: Mapped[str | None] = mapped_column(String(200), nullable=True)

    mess: Mapped["Mess"] = relationship(back_populates="weekly_menu_entries")


class Coupon(Base):
    __tablename__ = "coupons"
    __table_args__ = (
        UniqueConstraint("mess_id", "code", name="uq_coupons_mess_code"),
        CheckConstraint("discount_value >= 0", name="ck_coupons_discount_non_negative"),
        CheckConstraint("min_order_value >= 0", name="ck_coupons_min_order_non_negative"),
        CheckConstraint("usage_limit >= 0", name="ck_coupons_usage_limit_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    discount_type: Mapped[DiscountType] = mapped_column(_str_enum(DiscountType, "discount_type"), nullable=False)
    discount_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    max_discount_cap: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    min_order_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    applicable_categories: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    usage_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    per_customer_limit: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    mess: Mapped["Mess"] = relationship(back_populates="coupons")
    redemptions: Mapped[list["CouponRedemption"]] = relationship(back_populates="coupon")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("final_price >= 0", name="ck_orders_final_price_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    thali_id: Mapped[int] = mapped_column(ForeignKey("thalis.id"), index=True, nullable=False)
    coupon_id: Mapped[int | None] = mapped_column(ForeignKey("coupons.id"), nullable=True)
    original_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    final_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[OrderStatus] = mapped_column(
        _str_enum(OrderStatus, "order_status"),
        default=OrderStatus.CONFIRMED,
        nullable=False,
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        _str_enum(PaymentStatus, "payment_status"),
        default=PaymentStatus.PENDING,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["User"] = relationship(back_populates="orders")
    mess: Mapped["Mess"] = relationship(back_populates="orders")


class CouponRedemption(Base):
    __tablename__ = "coupon_redemptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    coupon_id: Mapped[int] = mapped_column(ForeignKey("coupons.id"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    coupon: Mapped["Coupon"] = relationship(back_populates="redemptions")


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    thali_id: Mapped[int] = mapped_column(ForeignKey("thalis.id"), nullable=False)
    plan_type: Mapped[SubscriptionPlan] = mapped_column(_str_enum(SubscriptionPlan, "subscription_plan"), nullable=False)
    status: Mapped[SubscriptionStatus] = mapped_column(
        _str_enum(SubscriptionStatus, "subscription_status"),
        default=SubscriptionStatus.ACTIVE,
        nullable=False,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    price_per_cycle: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["User"] = relationship(back_populates="subscriptions")
    mess: Mapped["Mess"] = relationship(back_populates="subscriptions")


class VerifiedVisit(Base):
    __tablename__ = "verified_visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    qr_token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["User"] = relationship(back_populates="verified_visits")
    mess: Mapped["Mess"] = relationship(back_populates="verified_visits")


class VerifiedReview(Base):
    __tablename__ = "verified_reviews"
    __table_args__ = (
        UniqueConstraint("customer_id", "mess_id", name="uq_verified_reviews_customer_mess"),
        CheckConstraint("taste BETWEEN 1 AND 5", name="ck_review_taste_range"),
        CheckConstraint("hygiene BETWEEN 1 AND 5", name="ck_review_hygiene_range"),
        CheckConstraint("quantity BETWEEN 1 AND 5", name="ck_review_quantity_range"),
        CheckConstraint("affordability BETWEEN 1 AND 5", name="ck_review_affordability_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    visit_id: Mapped[int | None] = mapped_column(ForeignKey("verified_visits.id"), nullable=True)
    taste: Mapped[int] = mapped_column(Integer, nullable=False)
    hygiene: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    affordability: Mapped[int] = mapped_column(Integer, nullable=False)
    overall: Mapped[float] = mapped_column(Float, nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["User"] = relationship(back_populates="verified_reviews")
    mess: Mapped["Mess"] = relationship(back_populates="verified_reviews")


class Favourite(Base):
    __tablename__ = "favourites"
    __table_args__ = (
        UniqueConstraint("customer_id", "mess_id", name="uq_favourites_customer_mess"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["User"] = relationship(back_populates="favourites")


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ComplaintStatus] = mapped_column(
        _str_enum(ComplaintStatus, "complaint_status"),
        default=ComplaintStatus.OPEN,
        nullable=False,
    )
    owner_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    mess: Mapped["Mess"] = relationship(back_populates="complaints")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="notifications")


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    reorder_threshold: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    mess: Mapped["Mess"] = relationship(back_populates="inventory_items")


class DailyExpense(Base):
    __tablename__ = "daily_expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    mess: Mapped["Mess"] = relationship(back_populates="daily_expenses")


class PendingChangeProposal(Base):
    __tablename__ = "pending_change_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mess_id: Mapped[int] = mapped_column(ForeignKey("messes.id"), index=True, nullable=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    source_type: Mapped[ProposalSourceType] = mapped_column(
        _str_enum(ProposalSourceType, "proposal_source_type"),
        nullable=False,
    )
    raw_command: Mapped[str] = mapped_column(Text, nullable=False)
    detected_action: Mapped[str] = mapped_column(String(100), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    before_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    after_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    uncertainty_flags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[ProposalStatus] = mapped_column(
        _str_enum(ProposalStatus, "proposal_status"),
        default=ProposalStatus.PENDING,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    mess: Mapped["Mess"] = relationship(back_populates="change_proposals")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    mess_id: Mapped[int | None] = mapped_column(ForeignKey("messes.id"), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False)
    before_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    after_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
