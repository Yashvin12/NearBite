from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas import (
    AdminSummaryResponse,
    CustomerSummaryResponse,
    OwnerSummaryResponse,
)
from app.db.models import (
    Complaint,
    ComplaintStatus,
    Favourite,
    Mess,
    Notification,
    Order,
    PendingChangeProposal,
    ProposalStatus,
    Region,
    Subscription,
    SubscriptionStatus,
    User,
    UserRole,
    VerifiedVisit,
)
from app.db.session import get_db

router = APIRouter(prefix="/api", tags=["portals"])


@router.get("/customer/summary", response_model=CustomerSummaryResponse)
def customer_summary(
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> CustomerSummaryResponse:
    order_count = db.scalar(select(func.count(Order.id)).where(Order.customer_id == current_user.id)) or 0
    sub_count = (
        db.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.customer_id == current_user.id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        )
        or 0
    )
    visit_count = (
        db.scalar(select(func.count(VerifiedVisit.id)).where(VerifiedVisit.customer_id == current_user.id))
        or 0
    )
    fav_count = (
        db.scalar(select(func.count(Favourite.id)).where(Favourite.customer_id == current_user.id)) or 0
    )
    unread_count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == current_user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    return CustomerSummaryResponse(
        user_id=current_user.id,
        role=current_user.role,
        order_count=order_count,
        active_subscription_count=sub_count,
        verified_visit_count=visit_count,
        favourite_count=fav_count,
        unread_notification_count=unread_count,
    )


@router.get("/owner/summary", response_model=OwnerSummaryResponse)
def owner_summary(
    current_user: User = Depends(require_role(UserRole.OWNER)),
    db: Session = Depends(get_db),
) -> OwnerSummaryResponse:
    mess_ids = db.scalars(select(Mess.id).where(Mess.owner_id == current_user.id)).all()
    if not mess_ids:
        return OwnerSummaryResponse(
            user_id=current_user.id,
            role=current_user.role,
            mess_count=0,
            pending_proposal_count=0,
            open_complaint_count=0,
        )
    pending_proposals = (
        db.scalar(
            select(func.count(PendingChangeProposal.id)).where(
                PendingChangeProposal.mess_id.in_(mess_ids),
                PendingChangeProposal.status == ProposalStatus.PENDING,
            )
        )
        or 0
    )
    open_complaints = (
        db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.mess_id.in_(mess_ids),
                Complaint.status.in_([ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING]),
            )
        )
        or 0
    )
    return OwnerSummaryResponse(
        user_id=current_user.id,
        role=current_user.role,
        mess_count=len(mess_ids),
        pending_proposal_count=pending_proposals,
        open_complaint_count=open_complaints,
    )


@router.get("/admin/summary", response_model=AdminSummaryResponse)
def admin_summary(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminSummaryResponse:
    region = db.get(Region, current_user.region_id) if current_user.region_id is not None else None
    if region is None:
        return AdminSummaryResponse(
            user_id=current_user.id,
            role=current_user.role,
            region_id=None,
            region_name=None,
            radius_km=None,
            mess_count=0,
            open_complaint_count=0,
        )
    mess_ids = db.scalars(select(Mess.id).where(Mess.region_id == region.id)).all()
    open_complaints = 0
    if mess_ids:
        open_complaints = (
            db.scalar(
                select(func.count(Complaint.id)).where(
                    Complaint.mess_id.in_(mess_ids),
                    Complaint.status.in_([ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING]),
                )
            )
            or 0
        )
    return AdminSummaryResponse(
        user_id=current_user.id,
        role=current_user.role,
        region_id=region.id,
        region_name=region.name,
        radius_km=region.radius_km,
        mess_count=len(mess_ids),
        open_complaint_count=open_complaints,
    )
