from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas import (
    AdminSummaryResponse,
    CustomerSummaryResponse,
    OwnerSummaryResponse,
)
from app.db.models import User, UserRole
from app.db.session import get_db
from app.domain.portals import PortalSummaryService

router = APIRouter(prefix="/api", tags=["portals"])


def _summary_service(db: Session = Depends(get_db)) -> PortalSummaryService:
    return PortalSummaryService(db)


@router.get("/customer/summary", response_model=CustomerSummaryResponse)
def customer_summary(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    service: PortalSummaryService = Depends(_summary_service),
) -> CustomerSummaryResponse:
    return CustomerSummaryResponse(**asdict(service.get_customer_summary(current_user)))


@router.get("/owner/summary", response_model=OwnerSummaryResponse)
def owner_summary(
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: PortalSummaryService = Depends(_summary_service),
) -> OwnerSummaryResponse:
    return OwnerSummaryResponse(**asdict(service.get_owner_summary(current_user)))


@router.get("/admin/summary", response_model=AdminSummaryResponse)
def admin_summary(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: PortalSummaryService = Depends(_summary_service),
) -> AdminSummaryResponse:
    return AdminSummaryResponse(**asdict(service.get_admin_summary(current_user)))
