from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.adapters.cyborg import RealCyborgAdapter
from app.core.config import settings
from app.db.base import Base
from app.db import session as db_session
from app.services.scenario_service import ScenarioService


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=db_session.engine)
    db_session.ensure_schema_compatibility()
    if settings.auto_seed_scenarios:
        db = db_session.SessionLocal()
        try:
            ScenarioService().ensure_seed_templates(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title="Cyber Game Backend",
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db")
def database_healthcheck() -> dict[str, str]:
    return db_session.check_database_connection()


@app.get("/health/runtime")
def runtime_healthcheck() -> dict[str, object]:
    real_adapter = RealCyborgAdapter()
    db_health = db_session.check_database_connection()
    cyborg_available = real_adapter.is_available()
    return {
        "appHost": settings.app_host,
        "appPort": settings.app_port,
        "simulationBackend": settings.simulation_backend,
        "autoSeedScenarios": settings.auto_seed_scenarios,
        "reportsDir": settings.reports_dir,
        "cyborgSourcePath": settings.cyborg_source_path,
        "database": {
            "url": db_session.summarize_database_url(settings.database_url),
            "driver": db_health.get("driver", "unknown"),
            "status": db_health.get("status", "unknown"),
        },
        "cyborg": {
            "available": cyborg_available,
            "detail": None if cyborg_available else str(real_adapter._cyborg_module_error),
        },
    }


app.include_router(api_router, prefix="/api/v1")
