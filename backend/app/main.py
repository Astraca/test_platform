"""FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_ai import router as ai_router
from app.api.routes_api_specs import router as api_specs_router
from app.api.routes_code_scans import router as code_scans_router
from app.api.routes_endpoints import router as endpoints_router
from app.api.routes_environments import router as environments_router
from app.api.routes_fixtures import router as fixtures_router
from app.api.routes_health import router as health_router
from app.api.routes_integration_runtime_configs import router as integration_runtime_configs_router
from app.api.routes_integrations import router as integrations_router
from app.api.routes_projects import router as projects_router
from app.api.routes_quality import router as quality_router
from app.api.routes_reports import router as reports_router
from app.api.routes_test_cases import router as test_cases_router
from app.api.routes_test_runs import router as test_runs_router
from app.api.routes_test_suites import router as test_suites_router
from app.api.routes_testpacks import router as testpacks_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine


def _ensure_tables() -> None:
    """Create database tables if they don't exist (dev convenience)."""
    try:
        Base.metadata.create_all(bind=engine)
    except Exception:
        pass  # let requests fail with a clear error


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    _ensure_tables()

    app = FastAPI(title=settings.app_name, version=settings.app_version)

    # CORS — allow frontend dev server
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    app.include_router(projects_router)
    app.include_router(environments_router)
    app.include_router(api_specs_router)
    app.include_router(endpoints_router)
    app.include_router(test_cases_router)
    app.include_router(test_suites_router)
    app.include_router(test_runs_router)
    app.include_router(quality_router)
    app.include_router(code_scans_router)
    app.include_router(testpacks_router)
    app.include_router(ai_router)
    app.include_router(fixtures_router)
    app.include_router(integrations_router)
    app.include_router(integration_runtime_configs_router)
    app.include_router(reports_router)
    return app


app = create_app()
