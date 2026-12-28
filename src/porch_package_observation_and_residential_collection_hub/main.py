"""Application factory and ASGI entry point."""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .api import build_api_router
from .config import load_settings
from .db import Base, build_engine, build_session_factory, get_session
from .security import actor_dependency


def create_app(*, database_url: str | None = None, api_keys: dict[str, str] | None = None, create_schema: bool | None = None) -> FastAPI:
    settings = load_settings()
    engine = build_engine(database_url or settings.database_url)
    session_factory = build_session_factory(engine)
    keys = settings.api_keys if api_keys is None else api_keys
    should_create_schema = settings.create_schema if create_schema is None else create_schema

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO), format="%(asctime)s %(levelname)s %(name)s %(message)s")
        if should_create_schema:
            Base.metadata.create_all(bind=engine)
        yield
        engine.dispose()

    application = FastAPI(
        title="PORCH Package Observation & Residential Collection Hub",
        version="0.2.0",
        description="Residential package intake, custody tracking, notification outbox and verified handover API.",
        lifespan=lifespan,
    )
    application.state.engine = engine
    application.state.session_factory = session_factory

    def session_dependency():
        yield from get_session(session_factory)

    actor = actor_dependency(keys)
    application.include_router(build_api_router(session_dependency, actor))

    @application.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))[:80]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @application.get("/health/live", tags=["operations"])
    def liveness():
        return {"status": "ok"}

    @application.get("/health/ready", tags=["operations"])
    def readiness():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return {"status": "ready", "database": "reachable"}
        except Exception:
            return JSONResponse(status_code=503, content={"status": "not_ready", "database": "unavailable"})

    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.is_dir():
        application.mount("/", StaticFiles(directory=str(static_dir), html=True), name="dashboard")
    return application


app = create_app()


def run() -> None:
    import uvicorn
    uvicorn.run("porch_package_observation_and_residential_collection_hub.main:app", host="0.0.0.0", port=8000, reload=False)
