"""FastAPI application factory for local hosting, Docker, and AWS Lambda."""

from pathlib import Path
import sys
import time
from typing import Any
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Ensure `backend/` root is on sys.path so `assignment_and_repair_engine` resolves
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.adapters.cognito_auth import CognitoJwtAuthAdapter
from app.adapters.dynamodb_repo import DynamoDBMultiTableRepository
from app.adapters.engine_adapter import AssignmentEngineAdapter
from app.adapters.local_auth import LocalJwtAuthAdapter
from app.adapters.sqlite_repo import SQLiteMultiTableRepository
from app.api.routes_auth import router as auth_router
from app.api.routes_events import router as events_router
from app.config import Settings, load_settings
from app.domain.services import SantasticSyncService
from app.errors import AppError
from app.logging_utils import log_operation
from app.ports.auth import IdentityProviderPort
from app.ports.repositories import RepositoryPort


def create_app(
    settings: Settings | None = None,
    repository: RepositoryPort | None = None,
    auth_provider: IdentityProviderPort | None = None,
) -> FastAPI:
    cfg = settings or load_settings()

    if repository is not None:
        repo = repository
    elif cfg.db_backend == "dynamodb":
        repo = DynamoDBMultiTableRepository(cfg)
    else:
        repo = SQLiteMultiTableRepository(cfg.sqlite_path)

    local_auth: LocalJwtAuthAdapter | None = None
    if auth_provider is not None:
        idp = auth_provider
        if isinstance(auth_provider, LocalJwtAuthAdapter):
            local_auth = auth_provider
    elif cfg.auth_mode == "cognito":
        idp = CognitoJwtAuthAdapter(cfg)
    else:
        local_auth = LocalJwtAuthAdapter(cfg)
        idp = local_auth

    engine = AssignmentEngineAdapter()
    service = SantasticSyncService(
        repo=repo,
        engine=engine,
        settings=cfg,
        local_auth=local_auth,
    )

    is_prod = cfg.environment in {"production", "prod", "staging"}
    app = FastAPI(
        title="Santastic Sync API",
        version="1.0.0",
        description="Privacy-first, disruption-resilient distributed Secret Santa platform.",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    app.state.settings = cfg
    app.state.repository = repo
    app.state.auth_provider = idp
    app.state.service = service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Correlation-Id"],
    )

    @app.middleware("http")
    async def privacy_safe_request_logging(request: Request, call_next: Any) -> Any:
        correlation_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        # Redact tokens from path before logging (e.g. /invitations/{token})
        parts = request.url.path.strip("/").split("/")
        safe_parts = [
            "[REDACTED_TOKEN]" if (i > 0 and parts[i - 1] == "invitations") else p
            for i, p in enumerate(parts)
        ]
        safe_op = f"{request.method} /{'/'.join(safe_parts)}"
        log_operation(
            operation=safe_op,
            status_code=response.status_code,
            duration_ms=duration_ms,
            correlation_id=correlation_id,
        )
        response.headers["X-Correlation-Id"] = correlation_id
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        body: dict[str, Any] = {
            "error": {
                "code": exc.code,
                "message": exc.message,
            }
        }
        if exc.details:
            body["error"].update(exc.details)
        return JSONResponse(status_code=exc.http_status, content=body)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Never echo raw input values back in validation errors (prevents leaking emails/secrets)
        fields = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
            fields.append(
                {
                    "field": loc or "request",
                    "reason": str(err.get("msg", "Invalid field value.")),
                }
            )
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "INVALID_PARTICIPANT_DATA",
                    "message": "One or more request fields are invalid.",
                    "fields": fields,
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected server error occurred.",
                }
            },
        )

    @app.get("/health", tags=["system"])
    @app.get("/api/v1/health", tags=["system"])
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "santastic-sync-api",
        }

    # Mount routes both at `/api/v1` (SPA prefix) and `/` (API Gateway HTTP API root)
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(events_router, prefix="/api/v1")
    app.include_router(auth_router)
    app.include_router(events_router)

    return app


_default_app: FastAPI | None = None


def __getattr__(name: str) -> Any:
    global _default_app
    if name == "app":
        if _default_app is None:
            _default_app = create_app()
        return _default_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
