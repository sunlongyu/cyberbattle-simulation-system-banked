from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.simulation import AnalysisResult
from app.schemas.simulation import AnalysisReportRead, AnalysisResultRead, ResultOverviewRead
from app.services.simulation_service import SimulationService

router = APIRouter()
service = SimulationService()


@router.get("", response_model=list[AnalysisResultRead])
def list_results(db: Session = Depends(get_db)) -> list[AnalysisResultRead]:
    return service.list_results(db)


@router.get("/overview", response_model=ResultOverviewRead)
def get_result_overview(db: Session = Depends(get_db)) -> ResultOverviewRead:
    return ResultOverviewRead(**service.get_result_overview(db))


@router.get("/{result_id}", response_model=AnalysisResultRead)
def get_result(result_id: str, db: Session = Depends(get_db)) -> AnalysisResultRead:
    result = db.get(AnalysisResult, result_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Result not found")
    return result


@router.get("/{result_id}/report-content", response_model=AnalysisReportRead)
def get_report_content(result_id: str, db: Session = Depends(get_db)) -> AnalysisReportRead:
    result = service.get_result(db, result_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Result not found")
    try:
        content = service.read_report_content(result)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return AnalysisReportRead(
        resultId=result.id,
        reportPath=result.report_path,
        content=content,
    )


@router.post("/{result_id}/regenerate", response_model=AnalysisResultRead)
def regenerate_report(result_id: str, db: Session = Depends(get_db)) -> AnalysisResultRead:
    result = service.get_result(db, result_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Result not found")

    source_session = service.get_latest_session_for_result(db, result)
    if source_session is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No simulation session is available to regenerate this report.",
        )

    return service.regenerate_result(db, result, source_session)


@router.post("/{simulation_id}/report", response_model=AnalysisResultRead, status_code=status.HTTP_201_CREATED)
def create_report(simulation_id: str, db: Session = Depends(get_db)) -> AnalysisResultRead:
    session = service.get(db, simulation_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Simulation not found")
    result = service.create_result(db, session)
    if session.status != "completed":
        service.complete(db, session)
    return result
