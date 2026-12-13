from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.api import auth, compatibility, monitoring, operations, sites, websocket, ml, treatment
from backend.app.core.config import Settings, get_settings
from backend.app.core.errors import error_payload, http_exception_handler, unhandled_exception_handler, validation_exception_handler
from backend.app.db.session import build_engine, build_session_factory
from backend.app.middleware.body_limit import BodyLimitMiddleware
from backend.app.middleware.request_id import RequestIdMiddleware
from backend.app.middleware.rate_limit import RateLimitMiddleware
from backend.app.services.events import WebSocketHub
from backend.app.services.predictions import PredictionService


def create_app(settings: Settings | None = None, engine=None) -> FastAPI:
    config = settings or get_settings()
    db_engine = engine or build_engine(config)
    session_factory = build_session_factory(db_engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        import asyncio
        from contextlib import suppress
        from backend.app.services.treatment_sessions import expire_sessions
        def reconcile():
            with app.state.session_factory() as session:
                expire_sessions(session)
        async def timeout_worker():
            while True:
                await asyncio.sleep(5)
                try:
                    await asyncio.to_thread(reconcile)
                except Exception:
                    import logging
                    logging.getLogger(__name__).warning('Treatment timeout reconciliation unavailable; transitions still enforce expiry')
        worker = asyncio.create_task(timeout_worker())
        try:
            yield
        finally:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker
        await app.state.websocket_hub.close_all()
        app.state.engine.dispose()

    application = FastAPI(
        title=config.app_name,
        version="1.0.0",
        description="Site-scoped water monitoring, telemetry and operations API. Outputs are observations and records, not a water-safety certification.",
        openapi_url=f"{config.api_prefix}/openapi.json",
        docs_url=f"{config.api_prefix}/docs",
        redoc_url=f"{config.api_prefix}/redoc",
        lifespan=lifespan,
    )
    application.state.settings = config
    application.state.engine = db_engine
    application.state.session_factory = session_factory
    application.state.websocket_hub = WebSocketHub()
    from backend.app.services.model_registry import CentralModelRegistry
    import csv
    from pathlib import Path
    application.state.model_registry = CentralModelRegistry()
    comparison_path = Path(__file__).resolve().parents[2] / 'ml/reports/training/forecast_metrics.csv'
    with comparison_path.open(encoding='utf-8') as comparison:
        application.state.model_comparison = list(csv.DictReader(comparison))
    application.state.prediction_service = PredictionService(model_dir=config.ml_model_path, registry=application.state.model_registry)
    application.add_exception_handler(StarletteHTTPException, http_exception_handler)
    application.add_exception_handler(RequestValidationError, validation_exception_handler)
    application.add_exception_handler(Exception, unhandled_exception_handler)
    application.add_middleware(BodyLimitMiddleware, max_bytes=config.max_payload_bytes)
    application.add_middleware(RateLimitMiddleware)
    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(CORSMiddleware, allow_origins=config.allowed_origins, allow_credentials=True,
                               allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                               allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID", "X-Device-Key-ID", "X-Device-Secret"])
    application.include_router(auth.router, prefix=config.api_prefix)
    application.include_router(compatibility.router, prefix=config.api_prefix)
    application.include_router(sites.router, prefix=config.api_prefix)
    application.include_router(monitoring.router, prefix=config.api_prefix)
    application.include_router(operations.router, prefix=config.api_prefix)
    application.include_router(ml.router, prefix=config.api_prefix)
    application.include_router(treatment.router, prefix=config.api_prefix)
    application.include_router(websocket.router)

    # The original contract described /me at the versioned API root.
    application.add_api_route(f"{config.api_prefix}/me", auth.me, methods=["GET"], response_model=auth.CurrentUser, tags=["authentication"])

    @application.get("/health/live", tags=["health"])
    def liveness():
        return {"status": "ok"}

    @application.get("/health/ready", tags=["health"])
    def readiness(request: Request):
        try:
            with request.app.state.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                revision = connection.execute(text("SELECT version_num FROM dbo.alembic_version")).scalar_one_or_none()
            if revision != "f8014a7d2001":
                return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                                    content=error_payload(request, "DATABASE_SCHEMA_NOT_READY", "Database migrations are not at the backend's expected revision"))
            return {"status": "ready", "database": "connected", "schema_revision": revision}
        except SQLAlchemyError:
            return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                                content=error_payload(request, "DATABASE_UNAVAILABLE", "Database is not ready"))

    @application.get("/api/v1/health/live", include_in_schema=False)
    def versioned_liveness():
        return {"status": "ok"}

    @application.get("/api/v1/health/ready", include_in_schema=False)
    def versioned_readiness(request: Request):
        return readiness(request)

    return application


app = create_app()
