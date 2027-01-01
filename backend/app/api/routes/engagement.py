from dataclasses import asdict

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_current_user, require_role
from app.api.schemas import (
    ComplaintCreatePayload,
    ComplaintResponse,
    FavouriteItemResponse,
    FavouriteToggleResponse,
    MarkAllReadResponse,
    MessReviewsResponse,
    NotificationResponse,
    NotificationsListResponse,
    OrderCreatePayload,
    OrderRepeatPayload,
    OrderResponse,
    QrTokenResponse,
    ReviewCreatePayload,
    ReviewEligibilityResponse,
    SubscriptionCreatePayload,
    SubscriptionResponse,
    VerifiedReviewResponse,
    VerifiedVisitResponse,
    VisitVerifyPayload,
)
from app.core.config import Settings
from app.db.models import User, UserRole
from app.db.session import get_db
from app.domain.engagement import EngagementService

router = APIRouter(prefix="/api", tags=["engagement"])


def _get_service(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> EngagementService:
    return EngagementService(
        db=db,
        settings=settings,
        cache=request.app.state.cache,
    )


# ----------------------------------------------------------------------
# Orders & Repeat Orders
# ----------------------------------------------------------------------


@router.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def place_order(
    payload: OrderCreatePayload,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> OrderResponse:
    record = service.place_order(
        current_user,
        mess_identifier=payload.mess_id,
        thali_id=payload.thali_id,
        coupon_code=payload.coupon_code,
    )
    return OrderResponse.model_validate(record)


@router.get("/orders", response_model=list[OrderResponse])
def list_orders(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> list[OrderResponse]:
    return [OrderResponse.model_validate(item) for item in service.list_orders(current_user)]


@router.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> OrderResponse:
    return OrderResponse.model_validate(service.get_order(current_user, order_id))


@router.post(
    "/orders/{order_id}/repeat",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def repeat_order(
    order_id: int,
    payload: OrderRepeatPayload | None = None,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> OrderResponse:
    record = service.repeat_order(
        current_user,
        order_id=order_id,
        coupon_code=payload.coupon_code if payload else None,
    )
    return OrderResponse.model_validate(record)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(
    order_id: int,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> OrderResponse:
    return OrderResponse.model_validate(service.cancel_order(current_user, order_id))


@router.post("/orders/{order_id}/complete", response_model=OrderResponse)
def complete_order(
    order_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER, UserRole.ADMIN)),
    service: EngagementService = Depends(_get_service),
) -> OrderResponse:
    return OrderResponse.model_validate(service.complete_order(current_user, order_id))


# ----------------------------------------------------------------------
# Subscriptions
# ----------------------------------------------------------------------


@router.post(
    "/subscriptions",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_subscription(
    payload: SubscriptionCreatePayload,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> SubscriptionResponse:
    record = service.create_subscription(
        current_user,
        mess_identifier=payload.mess_id,
        thali_id=payload.thali_id,
        plan_type=payload.plan_type,
        start_date=payload.start_date,
    )
    return SubscriptionResponse.model_validate(record)


@router.get("/subscriptions", response_model=list[SubscriptionResponse])
def list_subscriptions(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> list[SubscriptionResponse]:
    return [
        SubscriptionResponse.model_validate(item)
        for item in service.list_subscriptions(current_user)
    ]


@router.post("/subscriptions/{subscription_id}/cancel", response_model=SubscriptionResponse)
def cancel_subscription(
    subscription_id: int,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> SubscriptionResponse:
    return SubscriptionResponse.model_validate(
        service.cancel_subscription(current_user, subscription_id)
    )


# ----------------------------------------------------------------------
# QR Verified Visits
# ----------------------------------------------------------------------


@router.post("/messes/{mess_identifier}/qr-token", response_model=QrTokenResponse)
def issue_qr_token(
    mess_identifier: str,
    current_user: User = Depends(require_role(UserRole.OWNER, UserRole.ADMIN)),
    service: EngagementService = Depends(_get_service),
) -> QrTokenResponse:
    result = service.issue_qr_token(current_user, mess_identifier=mess_identifier)
    return QrTokenResponse(**asdict(result))


@router.post(
    "/visits/verify",
    response_model=VerifiedVisitResponse,
    status_code=status.HTTP_201_CREATED,
)
def verify_qr_visit(
    payload: VisitVerifyPayload,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> VerifiedVisitResponse:
    record = service.verify_qr_visit(
        current_user,
        mess_identifier=payload.mess_id,
        token=payload.token,
    )
    return VerifiedVisitResponse.model_validate(record)


@router.get("/visits", response_model=list[VerifiedVisitResponse])
def list_verified_visits(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> list[VerifiedVisitResponse]:
    return [
        VerifiedVisitResponse.model_validate(item)
        for item in service.list_verified_visits(current_user)
    ]


# ----------------------------------------------------------------------
# Verified Reviews
# ----------------------------------------------------------------------


@router.get("/messes/{mess_identifier}/reviews", response_model=MessReviewsResponse)
def list_mess_reviews(
    mess_identifier: str,
    service: EngagementService = Depends(_get_service),
) -> MessReviewsResponse:
    result = service.list_mess_reviews(mess_identifier=mess_identifier)
    return MessReviewsResponse.model_validate(asdict(result))


@router.get(
    "/messes/{mess_identifier}/reviews/eligibility",
    response_model=ReviewEligibilityResponse,
)
def review_eligibility(
    mess_identifier: str,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> ReviewEligibilityResponse:
    result = service.get_review_eligibility(current_user, mess_identifier=mess_identifier)
    return ReviewEligibilityResponse(**asdict(result))


@router.post(
    "/messes/{mess_identifier}/reviews",
    response_model=VerifiedReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_review(
    mess_identifier: str,
    payload: ReviewCreatePayload,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> VerifiedReviewResponse:
    record = service.submit_review(
        current_user,
        mess_identifier=mess_identifier,
        taste=payload.taste,
        hygiene=payload.hygiene,
        quantity=payload.quantity,
        affordability=payload.affordability,
        comment=payload.comment,
    )
    return VerifiedReviewResponse.model_validate(record)


# ----------------------------------------------------------------------
# Favourites
# ----------------------------------------------------------------------


@router.get("/favourites", response_model=list[FavouriteItemResponse])
def list_favourites(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> list[FavouriteItemResponse]:
    return [
        FavouriteItemResponse.model_validate(item)
        for item in service.list_favourites(current_user)
    ]


@router.post("/favourites/{mess_identifier}/toggle", response_model=FavouriteToggleResponse)
def toggle_favourite(
    mess_identifier: str,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> FavouriteToggleResponse:
    return FavouriteToggleResponse.model_validate(
        service.toggle_favourite(current_user, mess_identifier=mess_identifier)
    )


@router.delete("/favourites/{mess_identifier}", response_model=FavouriteToggleResponse)
def remove_favourite(
    mess_identifier: str,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> FavouriteToggleResponse:
    return FavouriteToggleResponse.model_validate(
        service.remove_favourite(current_user, mess_identifier=mess_identifier)
    )


# ----------------------------------------------------------------------
# Notifications
# ----------------------------------------------------------------------


@router.get("/notifications", response_model=NotificationsListResponse)
def list_notifications(
    current_user: User = Depends(get_current_user),
    service: EngagementService = Depends(_get_service),
) -> NotificationsListResponse:
    return NotificationsListResponse.model_validate(service.list_notifications(current_user))


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    service: EngagementService = Depends(_get_service),
) -> NotificationResponse:
    return NotificationResponse.model_validate(
        service.mark_notification_read(current_user, notification_id)
    )


@router.post("/notifications/read-all", response_model=MarkAllReadResponse)
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    service: EngagementService = Depends(_get_service),
) -> MarkAllReadResponse:
    updated = service.mark_all_notifications_read(current_user)
    return MarkAllReadResponse(updated_count=updated)


# ----------------------------------------------------------------------
# Complaints
# ----------------------------------------------------------------------


@router.post(
    "/complaints",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_complaint(
    payload: ComplaintCreatePayload,
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> ComplaintResponse:
    record = service.create_complaint(
        current_user,
        mess_identifier=payload.mess_id,
        category=payload.category,
        description=payload.description,
    )
    return ComplaintResponse.model_validate(record)


@router.get("/complaints", response_model=list[ComplaintResponse])
def list_complaints(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: EngagementService = Depends(_get_service),
) -> list[ComplaintResponse]:
    return [ComplaintResponse.model_validate(item) for item in service.list_complaints(current_user)]
