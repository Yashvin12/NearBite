from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_auth_service, get_current_user
from app.api.schemas import (
    AuthTokenResponse,
    LoginPayload,
    OtpRequestPayload,
    OtpRequestResponse,
    OtpVerifyPayload,
    OtpVerifyResponse,
    RegisterPayload,
    UserResponse,
)
from app.db.models import User
from app.domain.auth import AuthError, AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/otp/request", response_model=OtpRequestResponse)
def request_otp(
    payload: OtpRequestPayload,
    auth_service: AuthService = Depends(get_auth_service),
) -> OtpRequestResponse:
    result = auth_service.request_otp(identifier=payload.identifier, purpose=payload.purpose)
    return OtpRequestResponse.model_validate(result)


@router.post("/otp/verify", response_model=OtpVerifyResponse)
def verify_otp(
    payload: OtpVerifyPayload,
    auth_service: AuthService = Depends(get_auth_service),
) -> OtpVerifyResponse:
    try:
        verified = auth_service.verify_otp(
            identifier=payload.identifier,
            purpose=payload.purpose,
            code=payload.code,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return OtpVerifyResponse(verified=verified)


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterPayload,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthTokenResponse:
    try:
        token, user = auth_service.register(
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            password=payload.password,
            role=payload.role,
            dietary_preference=payload.dietary_preference,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginPayload,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthTokenResponse:
    try:
        token, user = auth_service.login(identifier=payload.identifier, password=payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
