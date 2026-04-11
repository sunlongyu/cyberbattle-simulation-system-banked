from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.evaluation import EvaluationOverviewRead, EvaluationRunRead
from app.services.evaluation_service import EvaluationService
from app.services.model_service import ModelService

router = APIRouter()
evaluation_service = EvaluationService()
model_service = ModelService()


@router.get("", response_model=list[EvaluationRunRead])
def list_evaluations(db: Session = Depends(get_db)) -> list[EvaluationRunRead]:
    return evaluation_service.list_runs(db)


@router.get("/overview", response_model=EvaluationOverviewRead)
def get_evaluation_overview(db: Session = Depends(get_db)) -> EvaluationOverviewRead:
    return EvaluationOverviewRead(**evaluation_service.get_overview(db))


@router.get("/{run_id}", response_model=EvaluationRunRead)
def get_evaluation_run(run_id: str, db: Session = Depends(get_db)) -> EvaluationRunRead:
    run = evaluation_service.get(db, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation run not found")
    return run


@router.post("/models/{model_id}/population-tournament", response_model=EvaluationRunRead, status_code=status.HTTP_201_CREATED)
def create_population_tournament(model_id: str, db: Session = Depends(get_db)) -> EvaluationRunRead:
    model = model_service.get(db, model_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    try:
        return evaluation_service.create_population_tournament(db, model)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
