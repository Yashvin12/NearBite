from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas import (
    AdminAnomaliesResponse,
    AdminBroadcastPayload,
    AdminBroadcastResponse,
    AdminComplaintResponse,
    AdminComplaintUpdatePayload,
    AdminKPIsResponse,
    AdminMapResponse,
    AdminMessResponse,
    AdminMessVerifyPayload,
    AdminMessVerifyResponse,
    AdminPricingMonitorResponse,
    AdminRegionConfigResponse,
    AdminRegionUpdatePayload,
)
from app.db.models import ComplaintStatus, User, UserRole, VerificationStatus
from app.db.session import get_db
from app.domain.admin import RegionalAdminService

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _get_admin_service(
    request: Request,
    db: Session = Depends(get_db),
) -> RegionalAdminService:
    return RegionalAdminService(db=db, cache=request.app.state.cache)


@router.get("/region", response_model=AdminRegionConfigResponse)
def get_region_config(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminRegionConfigResponse:
    return AdminRegionConfigResponse.model_validate(asdict(service.get_region_config(current_user)))


@router.patch("/region", response_model=AdminRegionConfigResponse)
def update_region_radius(
    payload: AdminRegionUpdatePayload,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminRegionConfigResponse:
    updated = service.update_region_radius(current_user, radius_km=payload.radius_km)
    return AdminRegionConfigResponse.model_validate(asdict(updated))


@router.get("/kpis", response_model=AdminKPIsResponse)
def get_regional_kpis(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminKPIsResponse:
    return AdminKPIsResponse.model_validate(service.get_kpis(current_user))


@router.get("/messes", response_model=list[AdminMessResponse])
def list_regional_messes(
    verification_status: VerificationStatus | None = Query(default=None),
    is_open: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> list[AdminMessResponse]:
    rows = service.list_messes(
        current_user,
        verification_status=verification_status,
        is_open=is_open,
        search=search,
    )
    return [AdminMessResponse.model_validate(row) for row in rows]


@router.post("/messes/{mess_id}/verify", response_model=AdminMessVerifyResponse)
def verify_regional_mess(
    mess_id: int,
    payload: AdminMessVerifyPayload,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminMessVerifyResponse:
    result = service.verify_mess(
        current_user,
        mess_id=mess_id,
        status=VerificationStatus(payload.status),
        notes=payload.notes,
    )
    return AdminMessVerifyResponse.model_validate(result)


@router.get("/map", response_model=AdminMapResponse)
def get_regional_map_data(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminMapResponse:
    return AdminMapResponse.model_validate(service.get_map_data(current_user))


@router.get("/pricing-monitor", response_model=AdminPricingMonitorResponse)
def get_pricing_monitor(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminPricingMonitorResponse:
    return AdminPricingMonitorResponse.model_validate(service.get_pricing_monitor(current_user))


@router.get("/complaints", response_model=list[AdminComplaintResponse])
def list_regional_complaints(
    status: ComplaintStatus | None = Query(default=None),
    category: str | None = Query(default=None),
    mess_id: int | None = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> list[AdminComplaintResponse]:
    rows = service.list_complaints(
        current_user,
        status=status,
        category=category,
        mess_id=mess_id,
    )
    return [AdminComplaintResponse.model_validate(row) for row in rows]


@router.patch("/complaints/{complaint_id}", response_model=AdminComplaintResponse)
def update_regional_complaint(
    complaint_id: int,
    payload: AdminComplaintUpdatePayload,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminComplaintResponse:
    row = service.update_complaint(
        current_user,
        complaint_id=complaint_id,
        status=payload.status,
        admin_notes=payload.admin_notes,
    )
    return AdminComplaintResponse.model_validate(row)


@router.post("/notifications/broadcast", response_model=AdminBroadcastResponse)
def broadcast_owner_notification(
    payload: AdminBroadcastPayload,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminBroadcastResponse:
    result = service.broadcast_owner_notification(
        current_user,
        title=payload.title,
        body=payload.body,
        notification_type=payload.notification_type,
        owner_ids=payload.owner_ids,
        verified_only=payload.verified_only,
    )
    return AdminBroadcastResponse.model_validate(result)


@router.get("/anomalies", response_model=AdminAnomaliesResponse)
def get_regional_anomalies(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> AdminAnomaliesResponse:
    return AdminAnomaliesResponse.model_validate(service.get_anomalies(current_user))


@router.get("/reports/export")
def export_regional_report(
    fmt: Literal["json", "csv"] = Query(default="json", alias="format"),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    service: RegionalAdminService = Depends(_get_admin_service),
) -> Response:
    content, media_type, filename = service.export_report(current_user, fmt=fmt)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
