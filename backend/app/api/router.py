from fastapi import APIRouter

from app.api.routes import models, results, scenarios, simulation, system

api_router = APIRouter()
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(scenarios.router, prefix="/scenarios", tags=["scenarios"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(simulation.router, prefix="/simulation", tags=["simulation"])
api_router.include_router(results.router, prefix="/results", tags=["results"])
