from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.strategy_model import (
    StrategyModelActivateResponse,
    StrategyModelCreate,
    StrategyModelOverviewRead,
    StrategyModelRead,
    StrategyModelTrainRequest,
)
from app.services.model_service import ModelService

router = APIRouter()
service = ModelService()


@router.get("", response_model=list[StrategyModelRead])
def list_models(db: Session = Depends(get_db)) -> list[StrategyModelRead]:
    return service.list(db)


@router.get("/active", response_model=StrategyModelRead | None)
def get_active_model(db: Session = Depends(get_db)) -> StrategyModelRead | None:
    return service.get_active(db)


@router.get("/overview", response_model=StrategyModelOverviewRead)
def get_model_overview(db: Session = Depends(get_db)) -> StrategyModelOverviewRead:
    return StrategyModelOverviewRead(**service.get_overview(db))


@router.post("/import", response_model=StrategyModelRead, status_code=status.HTTP_201_CREATED)
def import_model(payload: StrategyModelCreate, db: Session = Depends(get_db)) -> StrategyModelRead:
    return service.create(db, payload)


@router.post("/{model_id}/train", response_model=StrategyModelRead)
def train_model(model_id: str, payload: StrategyModelTrainRequest, db: Session = Depends(get_db)) -> StrategyModelRead:
    model = service.get(db, model_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    try:
        return service.train(db, model, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/{model_id}/activate", response_model=StrategyModelActivateResponse)
def activate_model(model_id: str, db: Session = Depends(get_db)) -> StrategyModelActivateResponse:
    model = service.get(db, model_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    try:
        active_model = service.activate(db, model)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return StrategyModelActivateResponse(id=active_model.id, status=active_model.status)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(model_id: str, db: Session = Depends(get_db)) -> Response:
    model = service.get(db, model_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    service.delete(db, model)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
