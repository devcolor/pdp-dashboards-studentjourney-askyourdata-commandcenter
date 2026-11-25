import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.db.session import SessionLocal, engine
from app.mock_data.analyst_views import refresh_views
from app.services.activity_settings import activity_settings
from app.services.attendance_settings import attendance_settings
from app.services.orientation_settings import orientation_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Schema changes belong to Alembic; startup never creates tables. It does remake the views
    # (the dashboards' records and the analyst views) so they always match the code.
    if settings.REFRESH_VIEWS_ON_STARTUP:
        await _refresh_views()
    yield
    await engine.dispose()


async def _refresh_views() -> None:
    """Remake the views, or say why not. Never stops the API from starting."""
    try:
        async with SessionLocal() as session:
            if skipped_because := await refresh_views(session):
                logger.warning("Views not remade: %s.", skipped_because)
    except Exception:  # an unreachable database shows on /health; the API still starts
        logger.exception("Couldn't remake the views at startup.")


def create_app() -> FastAPI:
    # Settings files someone edited by hand: wrong, and the API says why instead of starting.
    orientation_settings()
    attendance_settings()
    activity_settings()
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url=settings.docs_path,
        redoc_url=None,
        # Hides the docs page's long Schemas list. Each endpoint still shows its own shapes.
        swagger_ui_parameters={"defaultModelsExpandDepth": -1},
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    if settings.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
