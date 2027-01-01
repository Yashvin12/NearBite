from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes import admin as admin_routes
from app.api.routes import auth as auth_routes
from app.api.routes import chatbot as chatbot_routes
from app.api.routes import chatbot_tools as chatbot_tools_routes
from app.api.routes import discovery as discovery_routes
from app.api.routes import engagement as engagement_routes
from app.api.routes import owner as owner_routes
from app.api.routes import portals as portal_routes
from app.core.config import Settings, get_settings
from app.db.session import get_db, init_db
from app.domain.adapters import LocalOtpDeliveryAdapter, build_cache_adapter
from app.domain.ai_adapters import build_intent_extractor, build_ocr_adapter, build_stt_adapter
from app.domain.admin import AdminError
from app.domain.auth import AuthError
from app.domain.chatbot import ChatbotError, build_chatbot_adapter
from app.domain.engagement import EngagementError
from app.domain.owner import OwnerError


def create_app(settings: Settings | None = None) -> FastAPI:
    active_settings = settings or get_settings()
    if not active_settings.is_dev_or_test and not (
        active_settings.n8n_service_api_key and active_settings.n8n_service_api_key.strip()
    ):
        raise RuntimeError(
            "N8N_SERVICE_API_KEY must be configured when running outside dev/test environments"
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not hasattr(app.state, "skip_init_db"):
            init_db()
        yield

    app = FastAPI(
        title=active_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.settings = active_settings
    app.state.otp_delivery = LocalOtpDeliveryAdapter()
    app.state.cache = build_cache_adapter(active_settings.redis_url)
    app.state.intent_extractor = build_intent_extractor(active_settings)
    app.state.stt_port = build_stt_adapter(active_settings)
    app.state.ocr_port = build_ocr_adapter(active_settings)
    app.state.chatbot_port = build_chatbot_adapter(active_settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AuthError)
    async def auth_error_handler(_request: Request, exc: AuthError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=headers)

    @app.exception_handler(EngagementError)
    async def engagement_error_handler(_request: Request, exc: EngagementError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(OwnerError)
    async def owner_error_handler(_request: Request, exc: OwnerError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(AdminError)
    async def admin_error_handler(_request: Request, exc: AdminError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(ChatbotError)
    async def chatbot_error_handler(_request: Request, exc: ChatbotError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    app.include_router(admin_routes.router)
    app.include_router(auth_routes.router)
    app.include_router(chatbot_routes.router)
    app.include_router(chatbot_tools_routes.router)
    app.include_router(discovery_routes.router)
    app.include_router(engagement_routes.router)
    app.include_router(owner_routes.router)
    app.include_router(portal_routes.router)

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["system"])
    def ready(db: Session = Depends(get_db)) -> dict[str, str]:
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database unavailable",
            ) from exc
        return {"status": "ready", "database": "ok"}

    return app


app = create_app()
