"""Auth domain module encapsulating OTP, registration, login, and JWT logic."""

from dataclasses import dataclass
from datetime import timedelta

import jwt
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    as_utc,
    create_access_token,
    decode_access_token,
    generate_otp_code,
    hash_password,
    hash_secret_value,
    utcnow,
    verify_password,
    verify_secret_value,
)
from app.db.models import DietaryPreference, OtpPurpose, OtpVerification, User, UserRole
from app.domain.ports import OtpDeliveryPort


@dataclass(frozen=True)
class OtpRequestResult:
    identifier: str
    purpose: OtpPurpose
    expires_in_seconds: int
    debug_otp: str | None = None


class AuthError(Exception):
    """Domain error mapped cleanly to an HTTP status code and detail message."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def normalize_identifier(value: str) -> str:
    return value.strip().lower() if "@" in value else value.strip().replace(" ", "")


class AuthService:
    def __init__(self, db: Session, settings: Settings, otp_delivery: OtpDeliveryPort) -> None:
        self._db = db
        self._settings = settings
        self._otp_delivery = otp_delivery

    def request_otp(self, *, identifier: str, purpose: OtpPurpose) -> OtpRequestResult:
        normalized = normalize_identifier(identifier)
        code = generate_otp_code(6)
        expires_at = utcnow() + timedelta(minutes=self._settings.otp_expire_minutes)

        record = OtpVerification(
            identifier=normalized,
            purpose=purpose,
            code_hash=hash_secret_value(code, self._settings.jwt_secret_key),
            attempts=0,
            expires_at=expires_at,
        )
        self._db.add(record)
        self._db.commit()

        self._otp_delivery.deliver(identifier=normalized, code=code, purpose=purpose.value)

        return OtpRequestResult(
            identifier=normalized,
            purpose=purpose,
            expires_in_seconds=self._settings.otp_expire_minutes * 60,
            debug_otp=code if self._settings.is_dev_or_test else None,
        )

    def verify_otp(self, *, identifier: str, purpose: OtpPurpose, code: str) -> bool:
        normalized = normalize_identifier(identifier)
        record = self._db.scalar(
            select(OtpVerification)
            .where(
                OtpVerification.identifier == normalized,
                OtpVerification.purpose == purpose,
                OtpVerification.consumed_at.is_(None),
            )
            .order_by(OtpVerification.created_at.desc(), OtpVerification.id.desc())
        )
        if record is None:
            raise AuthError(400, "No active OTP request found for this identifier")

        if record.attempts >= self._settings.otp_max_attempts:
            raise AuthError(429, "Maximum OTP verification attempts exceeded")

        if as_utc(record.expires_at) < utcnow():
            raise AuthError(400, "OTP has expired; please request a new code")

        if not verify_secret_value(code.strip(), record.code_hash, self._settings.jwt_secret_key):
            record.attempts += 1
            self._db.commit()
            raise AuthError(400, "Invalid OTP code")

        record.verified_at = utcnow()
        self._db.commit()
        return True

    def register(
        self,
        *,
        full_name: str,
        email: str,
        phone: str,
        password: str,
        role: UserRole,
        dietary_preference: DietaryPreference = DietaryPreference.VEG,
    ) -> tuple[str, User]:
        if role == UserRole.ADMIN:
            raise AuthError(403, "Regional Admin accounts cannot be self-registered")

        norm_email = normalize_identifier(email)
        norm_phone = normalize_identifier(phone)

        otp_record = self._db.scalar(
            select(OtpVerification)
            .where(
                or_(
                    OtpVerification.identifier == norm_email,
                    OtpVerification.identifier == norm_phone,
                ),
                OtpVerification.purpose == OtpPurpose.REGISTER,
                OtpVerification.verified_at.is_not(None),
                OtpVerification.consumed_at.is_(None),
            )
            .order_by(OtpVerification.verified_at.desc(), OtpVerification.id.desc())
        )
        if otp_record is None:
            raise AuthError(400, "OTP verification is required before registration")

        if as_utc(otp_record.expires_at) < utcnow():
            raise AuthError(400, "Verified OTP has expired; please verify again")

        existing = self._db.scalar(
            select(User).where(or_(User.email == norm_email, User.phone == norm_phone))
        )
        if existing is not None:
            raise AuthError(409, "An account with this email or phone already exists")

        user = User(
            full_name=full_name.strip(),
            email=norm_email,
            phone=norm_phone,
            password_hash=hash_password(password),
            role=role,
            dietary_preference=dietary_preference,
            is_verified=True,
            is_active=True,
        )
        otp_record.consumed_at = utcnow()
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)

        token = create_access_token(
            subject=str(user.id),
            role=user.role.value,
            secret_key=self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
            expires_minutes=self._settings.jwt_expire_minutes,
        )
        return token, user

    def login(self, *, identifier: str, password: str) -> tuple[str, User]:
        normalized = normalize_identifier(identifier)
        user = self._db.scalar(
            select(User).where(or_(User.email == normalized, User.phone == normalized))
        )
        if user is None or not verify_password(password, user.password_hash):
            raise AuthError(401, "Invalid credentials")
        if not user.is_active:
            raise AuthError(403, "Account is inactive")

        token = create_access_token(
            subject=str(user.id),
            role=user.role.value,
            secret_key=self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
            expires_minutes=self._settings.jwt_expire_minutes,
        )
        return token, user

    def resolve_user_from_token(self, token: str) -> User:
        try:
            payload = decode_access_token(
                token,
                secret_key=self._settings.jwt_secret_key,
                algorithm=self._settings.jwt_algorithm,
            )
            subject = payload.get("sub")
            if subject is None:
                raise AuthError(401, "Invalid authentication token")
            user_id = int(subject)
        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise AuthError(401, "Invalid or expired authentication token") from exc

        user = self._db.get(User, user_id)
        if user is None or not user.is_active:
            raise AuthError(401, "Authenticated account not found or inactive")
        return user
