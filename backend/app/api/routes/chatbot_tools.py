from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_app_settings,
    get_optional_current_user,
    require_n8n_service_key,
    require_role,
)
from app.api.schemas import (
    ChatbotCustomerActivityResponse,
    ChatbotDiscoverResponse,
    ChatbotMessDetailResponse,
)
from app.core.config import Settings
from app.db.models import DietaryPreference, User, UserRole
from app.db.session import get_db
from app.domain.chatbot_tools import ChatbotToolService
from app.domain.discovery import DiscoveryFilters, SortOption

router = APIRouter(
    prefix="/api/chatbot/tools",
    tags=["chatbot-tools"],
    dependencies=[Depends(require_n8n_service_key)],
)


def _get_tool_service(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> ChatbotToolService:
    return ChatbotToolService(db=db, settings=settings, cache=request.app.state.cache)


def _resolve_verified_customer_id(
    *,
    requested_customer_id: int | None,
    current_user: User | None,
) -> int | None:
    if requested_customer_id is not None:
        if current_user is None or current_user.role != UserRole.CUSTOMER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customer identity must be verified with a Customer Bearer token",
            )
        if requested_customer_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-customer access is forbidden",
            )
        return current_user.id
    if current_user is not None and current_user.role == UserRole.CUSTOMER:
        return current_user.id
    return None


@router.get("/discover", response_model=ChatbotDiscoverResponse)
def discover_messes_tool(
    q: str | None = Query(default=None, max_length=200),
    locality: str | None = Query(default=None, max_length=120),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    dietary: DietaryPreference | None = Query(default=None),
    radius_km: float | None = Query(default=None, gt=0, le=50),
    max_price: Decimal | None = Query(default=None, ge=0),
    min_items: int | None = Query(default=None, ge=1, le=30),
    open_only: bool = Query(default=True),
    sort_by: SortOption = Query(default=SortOption.BEST_VALUE),
    limit: int = Query(default=10, ge=1, le=25),
    customer_id: int | None = Query(default=None, ge=1),
    current_user: User | None = Depends(get_optional_current_user),
    service: ChatbotToolService = Depends(_get_tool_service),
) -> ChatbotDiscoverResponse:
    verified_customer_id = _resolve_verified_customer_id(
        requested_customer_id=customer_id,
        current_user=current_user,
    )
    filters = DiscoveryFilters(
        q=q,
        locality=locality,
        lat=lat,
        lng=lng,
        dietary=dietary,
        open_only=open_only,
        radius_km=radius_km,
        max_price=max_price,
        min_items=min_items,
        sort_by=sort_by,
        customer_id=verified_customer_id,
    )
    return ChatbotDiscoverResponse.model_validate(
        service.discover_messes(filters, limit=limit)
    )


@router.get("/messes/{mess_identifier}", response_model=ChatbotMessDetailResponse)
def get_mess_detail_tool(
    mess_identifier: str,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    customer_id: int | None = Query(default=None, ge=1),
    current_user: User | None = Depends(get_optional_current_user),
    service: ChatbotToolService = Depends(_get_tool_service),
) -> ChatbotMessDetailResponse:
    verified_customer_id = _resolve_verified_customer_id(
        requested_customer_id=customer_id,
        current_user=current_user,
    )
    record = service.get_mess_detail(
        mess_identifier,
        lat=lat,
        lng=lng,
        customer_id=verified_customer_id,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mess not found",
        )
    return ChatbotMessDetailResponse.model_validate(record)


@router.get("/customer/activity", response_model=ChatbotCustomerActivityResponse)
def get_customer_activity_tool(
    customer_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: ChatbotToolService = Depends(_get_tool_service),
) -> ChatbotCustomerActivityResponse:
    if customer_id is not None and customer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-customer access is forbidden",
        )
    return ChatbotCustomerActivityResponse.model_validate(
        service.get_customer_activity(current_user)
    )
