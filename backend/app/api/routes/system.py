from fastapi import APIRouter, Depends
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.adapters.cyborg import AdapterConfigurationError, AdapterRuntimeError, RealCyborgAdapter
from app.core.config import settings
from app.db.session import check_database_connection, get_db
from app.models.simulation import AnalysisResult, SimulationSession
from app.models.strategy_model import StrategyModel
from app.schemas.system import SystemBootstrapRead, SystemCountsRead, SystemStatusRead
from app.schemas.workflow import DemoRunRequest, DemoRunResponse
from app.services.model_service import ModelService
from app.services.scenario_service import ScenarioService
from app.services.simulation_service import SimulationService

router = APIRouter()
scenario_service = ScenarioService()
model_service = ModelService()
simulation_service = SimulationService()


def _counts(db: Session) -> SystemCountsRead:
    return SystemCountsRead(
        scenarios=len(scenario_service.list(db)),
        templates=len(scenario_service.list_templates()),
        models=db.query(StrategyModel).count(),
        simulations=db.query(SimulationSession).count(),
        results=db.query(AnalysisResult).count(),
    )


@router.get("/status", response_model=SystemStatusRead)
def get_system_status(db: Session = Depends(get_db)) -> SystemStatusRead:
    db_status = check_database_connection()
    scenarios = scenario_service.list(db)
    scenario_names = [scenario.name for scenario in scenarios]
    cyborg_available = RealCyborgAdapter().is_available()

    notes: list[str] = []
    if not scenarios:
        notes.append("No scenarios are currently stored in the backend database.")
    if not cyborg_available and settings.simulation_backend in {"auto", "cyborg"}:
        notes.append("CybORG is unavailable, so real simulation mode cannot run.")
    if db_status["status"] != "ok":
        notes.append("Database connectivity is not healthy.")

    ready = db_status["status"] == "ok" and bool(scenarios)
    return SystemStatusRead(
        ready=ready,
        databaseStatus=db_status["status"],
        simulationBackend=settings.simulation_backend,
        cyborgAvailable=cyborg_available,
        seededScenarioNames=scenario_names,
        counts=_counts(db),
        notes=notes,
    )


@router.post("/bootstrap", response_model=SystemBootstrapRead)
def bootstrap_system(db: Session = Depends(get_db)) -> SystemBootstrapRead:
    imported = scenario_service.ensure_seed_templates(db)
    return SystemBootstrapRead(
        importedTemplates=[scenario.name for scenario in imported],
        scenarioIds=[scenario.id for scenario in imported],
        counts=_counts(db),
    )


@router.post("/demo-run", response_model=DemoRunResponse)
def run_demo_flow(payload: DemoRunRequest, db: Session = Depends(get_db)) -> DemoRunResponse:
    scenario = None
    if payload.scenario_id:
        scenario = scenario_service.get(db, payload.scenario_id)
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    else:
        scenarios = scenario_service.list(db)
        if not scenarios:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No scenarios available for demo flow.")
        scenario = scenarios[0]

    model = None
    if payload.model_id:
        model = model_service.get(db, payload.model_id)
        if model is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    else:
        model = model_service.get_preferred_for_scenario(db, scenario.id)

    try:
        simulation = simulation_service.start(db, scenario, model)
        latest_events = []
        for _ in range(max(payload.steps, 0)):
            simulation, latest_events = simulation_service.step(db, simulation)
    except AdapterConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except AdapterRuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    result = None
    if payload.generate_report:
        result = simulation_service.create_result(db, simulation)
        simulation = simulation_service.complete(db, simulation)

    return DemoRunResponse(
        scenarioId=scenario.id,
        modelId=None if model is None else model.id,
        simulation=simulation,
        events=latest_events,
        result=result,
        summary={
            "stepsExecuted": max(payload.steps, 0),
            "reportGenerated": result is not None,
            "simulationStatus": simulation.status,
            "resultId": None if result is None else result.id,
            "reportPath": None if result is None else result.report_path,
        },
    )
