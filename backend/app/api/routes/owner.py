from dataclasses import asdict

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas import (
    AuditLogResponse,
    DailyExpenseCreatePayload,
    DailyExpenseListResponse,
    DailyExpenseResponse,
    InventoryItemCreatePayload,
    InventoryItemResponse,
    InventoryItemUpdatePayload,
    InventoryListResponse,
    MessClosurePayload,
    MessClosureResponse,
    OwnerAICommandResponse,
    OwnerAITextCommandPayload,
    OwnerAnalyticsResponse,
    OwnerComplaintRespondPayload,
    OwnerComplaintResponse,
    OwnerCouponCreatePayload,
    OwnerCouponResponse,
    OwnerCouponUpdatePayload,
    OwnerMenuItemCreatePayload,
    OwnerMenuItemResponse,
    OwnerMenuItemUpdatePayload,
    OwnerMessResponse,
    OwnerOrderResponse,
    OwnerSubscriptionResponse,
    OwnerThaliCreatePayload,
    OwnerThaliResponse,
    OwnerThaliUpdatePayload,
    OwnerWeeklyMenuResponse,
    OwnerWeeklyMenuUpsertPayload,
    ProposalApprovePayload,
    ProposalApproveResponse,
    ProposalRejectPayload,
    ProposalRejectResponse,
    ProposalResponse,
)
from app.db.models import ProposalStatus, User, UserRole
from app.db.session import get_db
from app.domain.owner import OwnerAIAssistant, OwnerPortalService

router = APIRouter(prefix="/api/owner", tags=["owner"])


def _get_portal_service(
    request: Request,
    db: Session = Depends(get_db),
) -> OwnerPortalService:
    return OwnerPortalService(db=db, cache=request.app.state.cache)


def _get_ai_assistant(
    request: Request,
    db: Session = Depends(get_db),
) -> OwnerAIAssistant:
    return OwnerAIAssistant(
        db=db,
        intent_extractor=request.app.state.intent_extractor,
        stt_port=request.app.state.stt_port,
        ocr_port=request.app.state.ocr_port,
        cache=request.app.state.cache,
    )


# ----------------------------------------------------------------------
# Owned Messes
# ----------------------------------------------------------------------


@router.get("/messes", response_model=list[OwnerMessResponse])
def list_owned_messes(
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerMessResponse]:
    return [OwnerMessResponse.model_validate(item) for item in service.list_owned_messes(current_user)]


# ----------------------------------------------------------------------
# AI Command Assistant (Text / Voice / OCR)
# ----------------------------------------------------------------------


@router.post("/ai/text", response_model=OwnerAICommandResponse)
def submit_ai_text_command(
    payload: OwnerAITextCommandPayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    assistant: OwnerAIAssistant = Depends(_get_ai_assistant),
) -> OwnerAICommandResponse:
    result = assistant.process_text_command(
        current_user,
        mess_id=payload.mess_id,
        text=payload.text,
    )
    return OwnerAICommandResponse.model_validate(asdict(result))


@router.post("/ai/voice", response_model=OwnerAICommandResponse)
async def submit_ai_voice_command(
    mess_id: int = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    assistant: OwnerAIAssistant = Depends(_get_ai_assistant),
) -> OwnerAICommandResponse:
    audio_bytes = await file.read()
    result = assistant.process_voice_command(
        current_user,
        mess_id=mess_id,
        audio_bytes=audio_bytes,
        filename=file.filename or "command.wav",
        content_type=file.content_type,
    )
    return OwnerAICommandResponse.model_validate(asdict(result))


@router.post("/ai/ocr", response_model=OwnerAICommandResponse)
async def submit_ai_ocr_command(
    mess_id: int = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    assistant: OwnerAIAssistant = Depends(_get_ai_assistant),
) -> OwnerAICommandResponse:
    file_bytes = await file.read()
    result = assistant.process_ocr_command(
        current_user,
        mess_id=mess_id,
        file_bytes=file_bytes,
        filename=file.filename or "menu.png",
        content_type=file.content_type,
    )
    return OwnerAICommandResponse.model_validate(asdict(result))


# ----------------------------------------------------------------------
# Pending Change Proposals (Human-in-the-loop Approval)
# ----------------------------------------------------------------------


@router.get("/proposals", response_model=list[ProposalResponse])
def list_proposals(
    mess_id: int | None = Query(default=None),
    proposal_status: ProposalStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[ProposalResponse]:
    items = service.list_proposals(current_user, mess_id=mess_id, status=proposal_status)
    return [ProposalResponse.model_validate(item) for item in items]


@router.post("/proposals/{proposal_id}/approve", response_model=ProposalApproveResponse)
def approve_proposal(
    proposal_id: int,
    payload: ProposalApprovePayload | None = None,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> ProposalApproveResponse:
    result = service.approve_proposal(
        current_user,
        proposal_id=proposal_id,
        edited_payload=payload.edited_payload if payload else None,
    )
    return ProposalApproveResponse.model_validate(result)


@router.post("/proposals/{proposal_id}/reject", response_model=ProposalRejectResponse)
def reject_proposal(
    proposal_id: int,
    payload: ProposalRejectPayload | None = None,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> ProposalRejectResponse:
    result = service.reject_proposal(
        current_user,
        proposal_id=proposal_id,
        reason=payload.reason if payload else None,
    )
    return ProposalRejectResponse.model_validate(result)


# ----------------------------------------------------------------------
# Direct Mess Closure, Menu Items, Thalis, Weekly Menu & Coupons
# ----------------------------------------------------------------------


@router.patch("/messes/{mess_id}/closure", response_model=MessClosureResponse)
def update_mess_closure(
    mess_id: int,
    payload: MessClosurePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> MessClosureResponse:
    return MessClosureResponse.model_validate(
        service.update_mess_closure(
            current_user,
            mess_id=mess_id,
            is_open=payload.is_open,
            reason=payload.reason,
        )
    )


@router.get("/messes/{mess_id}/menu-items", response_model=list[OwnerMenuItemResponse])
def list_menu_items(
    mess_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerMenuItemResponse]:
    return [
        OwnerMenuItemResponse.model_validate(item)
        for item in service.list_menu_items(current_user, mess_id=mess_id)
    ]


@router.post(
    "/messes/{mess_id}/menu-items",
    response_model=OwnerMenuItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_menu_item(
    mess_id: int,
    payload: OwnerMenuItemCreatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerMenuItemResponse:
    return OwnerMenuItemResponse.model_validate(
        service.create_menu_item(
            current_user,
            mess_id=mess_id,
            name=payload.name,
            dietary_preference=payload.dietary_preference,
            quantity_note=payload.quantity_note,
            is_available=payload.is_available,
        )
    )


@router.patch("/menu-items/{item_id}", response_model=OwnerMenuItemResponse)
def update_menu_item(
    item_id: int,
    payload: OwnerMenuItemUpdatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerMenuItemResponse:
    return OwnerMenuItemResponse.model_validate(
        service.update_menu_item(
            current_user,
            item_id=item_id,
            name=payload.name,
            dietary_preference=payload.dietary_preference,
            quantity_note=payload.quantity_note,
            is_available=payload.is_available,
        )
    )


@router.delete("/menu-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_menu_item(
    item_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> Response:
    service.delete_menu_item(current_user, item_id=item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/messes/{mess_id}/thalis", response_model=list[OwnerThaliResponse])
def list_thalis(
    mess_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerThaliResponse]:
    return [
        OwnerThaliResponse.model_validate(item)
        for item in service.list_thalis(current_user, mess_id=mess_id)
    ]


@router.post(
    "/messes/{mess_id}/thalis",
    response_model=OwnerThaliResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_thali(
    mess_id: int,
    payload: OwnerThaliCreatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerThaliResponse:
    return OwnerThaliResponse.model_validate(
        service.create_thali(
            current_user,
            mess_id=mess_id,
            name=payload.name,
            dietary_preference=payload.dietary_preference,
            original_price=payload.original_price,
            description=payload.description,
            is_available=payload.is_available,
            is_signature=payload.is_signature,
        )
    )


@router.patch("/thalis/{thali_id}", response_model=OwnerThaliResponse)
def update_thali(
    thali_id: int,
    payload: OwnerThaliUpdatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerThaliResponse:
    return OwnerThaliResponse.model_validate(
        service.update_thali(
            current_user,
            thali_id=thali_id,
            name=payload.name,
            dietary_preference=payload.dietary_preference,
            original_price=payload.original_price,
            description=payload.description,
            is_available=payload.is_available,
            is_signature=payload.is_signature,
        )
    )


@router.get("/messes/{mess_id}/weekly-menu", response_model=list[OwnerWeeklyMenuResponse])
def list_weekly_menu(
    mess_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerWeeklyMenuResponse]:
    return [
        OwnerWeeklyMenuResponse.model_validate(item)
        for item in service.list_weekly_menu(current_user, mess_id=mess_id)
    ]


@router.put("/messes/{mess_id}/weekly-menu", response_model=OwnerWeeklyMenuResponse)
def upsert_weekly_menu(
    mess_id: int,
    payload: OwnerWeeklyMenuUpsertPayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerWeeklyMenuResponse:
    return OwnerWeeklyMenuResponse.model_validate(
        service.upsert_weekly_menu_entry(
            current_user,
            mess_id=mess_id,
            day_of_week=payload.day_of_week,
            meal_slot=payload.meal_slot,
            time_window=payload.time_window,
            dietary_preference=payload.dietary_preference,
            items_summary=payload.items_summary,
            thali_id=payload.thali_id,
            quantity_note=payload.quantity_note,
        )
    )


@router.get("/messes/{mess_id}/coupons", response_model=list[OwnerCouponResponse])
def list_coupons(
    mess_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerCouponResponse]:
    return [
        OwnerCouponResponse.model_validate(item)
        for item in service.list_coupons(current_user, mess_id=mess_id)
    ]


@router.post(
    "/messes/{mess_id}/coupons",
    response_model=OwnerCouponResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_coupon(
    mess_id: int,
    payload: OwnerCouponCreatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerCouponResponse:
    return OwnerCouponResponse.model_validate(
        service.create_coupon(
            current_user,
            mess_id=mess_id,
            code=payload.code,
            title=payload.title,
            discount_type=payload.discount_type,
            discount_value=payload.discount_value,
            min_order_value=payload.min_order_value,
            max_discount_cap=payload.max_discount_cap,
            applicable_categories=payload.applicable_categories,
            expires_at=payload.expires_at,
            usage_limit=payload.usage_limit,
            per_customer_limit=payload.per_customer_limit,
            is_active=payload.is_active,
        )
    )


@router.patch("/coupons/{coupon_id}", response_model=OwnerCouponResponse)
def update_coupon(
    coupon_id: int,
    payload: OwnerCouponUpdatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerCouponResponse:
    return OwnerCouponResponse.model_validate(
        service.update_coupon(
            current_user,
            coupon_id=coupon_id,
            title=payload.title,
            is_active=payload.is_active,
            usage_limit=payload.usage_limit,
            expires_at=payload.expires_at,
        )
    )


# ----------------------------------------------------------------------
# Inventory & Daily Expenses
# ----------------------------------------------------------------------


@router.get("/messes/{mess_id}/inventory", response_model=InventoryListResponse)
def list_inventory(
    mess_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> InventoryListResponse:
    return InventoryListResponse.model_validate(service.list_inventory(current_user, mess_id=mess_id))


@router.post(
    "/messes/{mess_id}/inventory",
    response_model=InventoryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_inventory_item(
    mess_id: int,
    payload: InventoryItemCreatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> InventoryItemResponse:
    return InventoryItemResponse.model_validate(
        service.create_inventory_item(
            current_user,
            mess_id=mess_id,
            name=payload.name,
            quantity=payload.quantity,
            unit=payload.unit,
            reorder_threshold=payload.reorder_threshold,
        )
    )


@router.patch("/inventory/{item_id}", response_model=InventoryItemResponse)
def update_inventory_item(
    item_id: int,
    payload: InventoryItemUpdatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> InventoryItemResponse:
    return InventoryItemResponse.model_validate(
        service.update_inventory_item(
            current_user,
            item_id=item_id,
            name=payload.name,
            quantity=payload.quantity,
            unit=payload.unit,
            reorder_threshold=payload.reorder_threshold,
        )
    )


@router.delete("/inventory/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_inventory_item(
    item_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> Response:
    service.delete_inventory_item(current_user, item_id=item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/messes/{mess_id}/expenses", response_model=DailyExpenseListResponse)
def list_expenses(
    mess_id: int,
    days: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> DailyExpenseListResponse:
    return DailyExpenseListResponse.model_validate(
        service.list_expenses(current_user, mess_id=mess_id, days=days)
    )


@router.post(
    "/messes/{mess_id}/expenses",
    response_model=DailyExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_expense(
    mess_id: int,
    payload: DailyExpenseCreatePayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> DailyExpenseResponse:
    return DailyExpenseResponse.model_validate(
        service.create_expense(
            current_user,
            mess_id=mess_id,
            category=payload.category,
            amount=payload.amount,
            expense_date=payload.expense_date,
            note=payload.note,
        )
    )


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> Response:
    service.delete_expense(current_user, expense_id=expense_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------
# Subscriptions, Orders, Complaints, Audit Logs & Analytics
# ----------------------------------------------------------------------


@router.get("/messes/{mess_id}/subscriptions", response_model=list[OwnerSubscriptionResponse])
def list_subscriptions(
    mess_id: int,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerSubscriptionResponse]:
    return [
        OwnerSubscriptionResponse.model_validate(item)
        for item in service.list_subscriptions(current_user, mess_id=mess_id)
    ]


@router.get("/messes/{mess_id}/orders", response_model=list[OwnerOrderResponse])
def list_orders(
    mess_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerOrderResponse]:
    return [
        OwnerOrderResponse.model_validate(item)
        for item in service.list_orders(current_user, mess_id=mess_id, limit=limit)
    ]


@router.get("/complaints", response_model=list[OwnerComplaintResponse])
def list_complaints(
    mess_id: int | None = Query(default=None),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[OwnerComplaintResponse]:
    return [
        OwnerComplaintResponse.model_validate(item)
        for item in service.list_complaints(current_user, mess_id=mess_id)
    ]


@router.post("/complaints/{complaint_id}/respond", response_model=OwnerComplaintResponse)
def respond_to_complaint(
    complaint_id: int,
    payload: OwnerComplaintRespondPayload,
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerComplaintResponse:
    return OwnerComplaintResponse.model_validate(
        service.respond_to_complaint(
            current_user,
            complaint_id=complaint_id,
            owner_response=payload.owner_response,
            status=payload.status,
        )
    )


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    mess_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> list[AuditLogResponse]:
    return [
        AuditLogResponse.model_validate(item)
        for item in service.list_audit_logs(current_user, mess_id=mess_id, limit=limit)
    ]


@router.get("/analytics", response_model=OwnerAnalyticsResponse)
def get_analytics(
    mess_id: int | None = Query(default=None),
    current_user: User = Depends(require_role(UserRole.OWNER)),
    service: OwnerPortalService = Depends(_get_portal_service),
) -> OwnerAnalyticsResponse:
    return OwnerAnalyticsResponse.model_validate(service.get_analytics(current_user, mess_id=mess_id))
