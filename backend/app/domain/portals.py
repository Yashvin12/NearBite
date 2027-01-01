"""Domain service for role-scoped portal summary counts (ADR-0005)."""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
from app.domain.geo import GeoRepository


@dataclass(frozen=True)
class CustomerSummary:
    user_id: int
    role: UserRole
    order_count: int
    active_subscription_count: int
    verified_visit_count: int
    favourite_count: int
    unread_notification_count: int


@dataclass(frozen=True)
class OwnerSummary:
    user_id: int
    role: UserRole
    mess_count: int
    pending_proposal_count: int
    open_complaint_count: int


@dataclass(frozen=True)
class AdminSummary:
    user_id: int
    role: UserRole
    region_id: int | None
    region_name: str | None
    radius_km: float | None
    mess_count: int
    open_complaint_count: int


class PortalSummaryService:
    def __init__(self, db: Session) -> None:
        self._db = db

    def _count_open_complaints(self, mess_ids: list[int]) -> int:
        if not mess_ids:
            return 0
        return (
            self._db.scalar(
                select(func.count(Complaint.id)).where(
                    Complaint.mess_id.in_(mess_ids),
                    Complaint.status.in_([ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING]),
                )
            )
            or 0
        )

    def get_customer_summary(self, customer: User) -> CustomerSummary:
        order_count = (
            self._db.scalar(select(func.count(Order.id)).where(Order.customer_id == customer.id)) or 0
        )
        sub_count = (
            self._db.scalar(
                select(func.count(Subscription.id)).where(
                    Subscription.customer_id == customer.id,
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
            )
            or 0
        )
        visit_count = (
            self._db.scalar(
                select(func.count(VerifiedVisit.id)).where(VerifiedVisit.customer_id == customer.id)
            )
            or 0
        )
        fav_count = (
            self._db.scalar(
                select(func.count(Favourite.id)).where(Favourite.customer_id == customer.id)
            )
            or 0
        )
        unread_count = (
            self._db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == customer.id,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )
        return CustomerSummary(
            user_id=customer.id,
            role=customer.role,
            order_count=order_count,
            active_subscription_count=sub_count,
            verified_visit_count=visit_count,
            favourite_count=fav_count,
            unread_notification_count=unread_count,
        )

    def get_owner_summary(self, owner: User) -> OwnerSummary:
        mess_ids = list(self._db.scalars(select(Mess.id).where(Mess.owner_id == owner.id)).all())
        pending_proposals = (
            self._db.scalar(
                select(func.count(PendingChangeProposal.id)).where(
                    PendingChangeProposal.mess_id.in_(mess_ids),
                    PendingChangeProposal.status == ProposalStatus.PENDING,
                )
            )
            or 0
            if mess_ids
            else 0
        )
        return OwnerSummary(
            user_id=owner.id,
            role=owner.role,
            mess_count=len(mess_ids),
            pending_proposal_count=pending_proposals,
            open_complaint_count=self._count_open_complaints(mess_ids),
        )

    def get_admin_summary(self, admin: User) -> AdminSummary:
        region = self._db.get(Region, admin.region_id) if admin.region_id is not None else None
        if region is None:
            return AdminSummary(
                user_id=admin.id,
                role=admin.role,
                region_id=None,
                region_name=None,
                radius_km=None,
                mess_count=0,
                open_complaint_count=0,
            )
        distances = GeoRepository(self._db).find_messes_within_radius(
            center_lat=region.center_lat,
            center_lng=region.center_lng,
            radius_km=region.radius_km,
            region_id=None,
        )
        mess_ids = [item.mess.id for item in distances]
        return AdminSummary(
            user_id=admin.id,
            role=admin.role,
            region_id=region.id,
            region_name=region.name,
            radius_km=region.radius_km,
            mess_count=len(mess_ids),
            open_complaint_count=self._count_open_complaints(mess_ids),
        )
