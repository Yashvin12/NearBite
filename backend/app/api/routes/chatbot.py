from dataclasses import asdict
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_optional_current_user
from app.api.schemas import ChatbotMessagePayload, ChatbotMessageResponse
from app.core.config import Settings
from app.db.models import User
from app.db.session import get_db
from app.domain.chatbot import ChatbotService, LocalFallbackChatbotAdapter
from app.domain.chatbot_tools import ChatbotToolService
from app.domain.ports import ChatbotLocationContext, ChatbotPort

router = APIRouter(prefix="/api/chatbot", tags=["chatbot"])


def _get_chatbot_service(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    current_user: User | None = Depends(get_optional_current_user),
) -> ChatbotService:
    # Bind the active request DB session at the composition root so ChatbotService
    # can serve verified Customer activity in-process and bind LocalFallbackChatbotAdapter
    # when offline fallback is active without inspecting concrete adapters inside the domain.
    port: ChatbotPort = request.app.state.chatbot_port
    tool_service = ChatbotToolService(
        db=db,
        settings=settings,
        cache=request.app.state.cache,
    )
    if isinstance(port, LocalFallbackChatbotAdapter):
        port = LocalFallbackChatbotAdapter(
            tool_service=tool_service,
            current_user=current_user,
        )
    return ChatbotService(
        db=db,
        chatbot_port=port,
        intent_extractor=request.app.state.intent_extractor,
        stt_port=request.app.state.stt_port,
        ocr_port=request.app.state.ocr_port,
        cache=request.app.state.cache,
        tool_service=tool_service,
    )


@router.post("/message", response_model=ChatbotMessageResponse)
def send_chatbot_message(
    payload: ChatbotMessagePayload,
    current_user: User | None = Depends(get_optional_current_user),
    service: ChatbotService = Depends(_get_chatbot_service),
) -> ChatbotMessageResponse:
    session_id = payload.session_id or uuid4().hex
    location = (
        ChatbotLocationContext(locality=payload.locality, lat=payload.lat, lng=payload.lng)
        if any(v is not None for v in (payload.locality, payload.lat, payload.lng))
        else None
    )
    reply = service.send_message(
        message=payload.message,
        session_id=session_id,
        current_user=current_user,
        location=location,
        mess_id=payload.mess_id,
    )
    return ChatbotMessageResponse.model_validate(asdict(reply))
