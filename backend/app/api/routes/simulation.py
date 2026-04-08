from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.adapters.cyborg import AdapterConfigurationError, AdapterRuntimeError
from app.db.session import get_db
from app.schemas.simulation import (
    SimulationControlResponse,
    SimulationEventRead,
    SimulationOverviewRead,
    SimulationStartRequest,
    SimulationStateRead,
    SimulationSummaryRead,
)
from app.services.model_service import ModelService
from app.services.scenario_service import ScenarioService
from app.services.simulation_service import SimulationService

router = APIRouter()
simulation_service = SimulationService()
scenario_service = ScenarioService()
model_service = ModelService()


def _get_simulation_or_404(db: Session, simulation_id: str):
    session = simulation_service.get(db, simulation_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Simulation not found")
    return session


@router.post("/start", response_model=SimulationStateRead, status_code=status.HTTP_201_CREATED)
def start_simulation(payload: SimulationStartRequest, db: Session = Depends(get_db)) -> SimulationStateRead:
    scenario = scenario_service.get(db, payload.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    model = None
    if payload.model_id:
        model = model_service.get(db, payload.model_id)
        if model is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    else:
        model = model_service.get_preferred_for_scenario(db, payload.scenario_id)
    try:
        return simulation_service.start(db, scenario, model)
    except AdapterConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("", response_model=list[SimulationSummaryRead])
def list_simulations(db: Session = Depends(get_db)) -> list[SimulationSummaryRead]:
    return simulation_service.list_sessions(db)


@router.get("/overview", response_model=SimulationOverviewRead)
def get_simulation_overview(db: Session = Depends(get_db)) -> SimulationOverviewRead:
    sessions = simulation_service.list_sessions(db)
    active_session = simulation_service.get_active_session(db)
    latest_result = simulation_service.get_latest_result(db)
    return SimulationOverviewRead(
        activeSimulationId=None if active_session is None else active_session.id,
        latestResultId=None if latest_result is None else latest_result.id,
        counts={
            "sessions": len(sessions),
            "running": sum(1 for session in sessions if session.status == "running"),
            "paused": sum(1 for session in sessions if session.status == "paused"),
            "idle": sum(1 for session in sessions if session.status == "idle"),
            "completed": sum(1 for session in sessions if session.status == "completed"),
        },
        simulations=sessions,
    )


@router.post("/{simulation_id}/step", response_model=SimulationControlResponse)
def step_simulation(simulation_id: str, db: Session = Depends(get_db)) -> SimulationControlResponse:
    session = _get_simulation_or_404(db, simulation_id)
    try:
        session, events = simulation_service.step(db, session)
    except AdapterRuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return SimulationControlResponse(
        simulation=session,
        latestEvents=events,
    )


@router.post("/{simulation_id}/pause", response_model=SimulationStateRead)
def pause_simulation(simulation_id: str, db: Session = Depends(get_db)) -> SimulationStateRead:
    session = _get_simulation_or_404(db, simulation_id)
    return simulation_service.pause(db, session)


@router.post("/{simulation_id}/reset", response_model=SimulationStateRead)
def reset_simulation(simulation_id: str, db: Session = Depends(get_db)) -> SimulationStateRead:
    session = _get_simulation_or_404(db, simulation_id)
    scenario = scenario_service.get(db, session.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    model = None
    if session.strategy_model_id:
        model = model_service.get(db, session.strategy_model_id)
    try:
        return simulation_service.reset(db, session, scenario, model)
    except AdapterConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/{simulation_id}/state", response_model=SimulationStateRead)
def get_simulation_state(simulation_id: str, db: Session = Depends(get_db)) -> SimulationStateRead:
    return _get_simulation_or_404(db, simulation_id)


@router.get("/{simulation_id}/events", response_model=list[SimulationEventRead])
def get_simulation_events(simulation_id: str, db: Session = Depends(get_db)) -> list[SimulationEventRead]:
    session = _get_simulation_or_404(db, simulation_id)
    return simulation_service.list_events(db, session)
