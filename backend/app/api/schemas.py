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
