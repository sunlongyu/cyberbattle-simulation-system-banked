from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.scenario import ScenarioCreate, ScenarioRead, ScenarioTemplateRead, ScenarioUpdate
from app.services.scenario_service import ScenarioService

router = APIRouter()
service = ScenarioService()


@router.get("", response_model=list[ScenarioRead])
def list_scenarios(db: Session = Depends(get_db)) -> list[ScenarioRead]:
    return service.list(db)


@router.get("/templates", response_model=list[ScenarioTemplateRead])
def list_scenario_templates() -> list[ScenarioTemplateRead]:
    return [
        ScenarioTemplateRead(
            templateId=template.template_id,
            name=template.name,
            description=template.description,
        )
        for template in service.list_templates()
    ]


@router.post("/templates/{template_id}/import", response_model=ScenarioRead, status_code=status.HTTP_201_CREATED)
def import_scenario_template(template_id: str, db: Session = Depends(get_db)) -> ScenarioRead:
    try:
        return service.import_template(db, template_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{scenario_id}", response_model=ScenarioRead)
def get_scenario(scenario_id: str, db: Session = Depends(get_db)) -> ScenarioRead:
    scenario = service.get(db, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    return scenario


@router.post("", response_model=ScenarioRead, status_code=status.HTTP_201_CREATED)
def create_scenario(payload: ScenarioCreate, db: Session = Depends(get_db)) -> ScenarioRead:
    return service.create(db, payload)


@router.put("/{scenario_id}", response_model=ScenarioRead)
def update_scenario(scenario_id: str, payload: ScenarioUpdate, db: Session = Depends(get_db)) -> ScenarioRead:
    scenario = service.get(db, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    return service.update(db, scenario, payload)


@router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(scenario_id: str, db: Session = Depends(get_db)) -> Response:
    scenario = service.get(db, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    service.delete(db, scenario)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
