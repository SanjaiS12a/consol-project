"""FastAPI application entry point for TextileOS Phase 1."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routers import audit, auth, customers, fabric, orders, payments, stages, sync


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Ensure local dev schema exists when running without Alembic bootstrap
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="TextileOS Phase 1 Core DB, Offline Deduplication & JWT RBAC API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "textileos-api", "phase": "1"}

    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(customers.router, prefix=prefix)
    app.include_router(orders.router, prefix=prefix)
    app.include_router(stages.router, prefix=prefix)
    app.include_router(fabric.router, prefix=prefix)
    app.include_router(payments.router, prefix=prefix)
    app.include_router(sync.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)

    return app


app = create_app()
