from pydantic import BaseModel, Field

from app.schemas.simulation import AnalysisResultRead, SimulationEventRead, SimulationStateRead


class DemoRunRequest(BaseModel):
    scenario_id: str | None = Field(default=None, alias="scenarioId")
    model_id: str | None = Field(default=None, alias="modelId")
    steps: int = 1
    generate_report: bool = Field(default=True, alias="generateReport")

    model_config = {"populate_by_name": True}


class DemoRunResponse(BaseModel):
    scenario_id: str = Field(alias="scenarioId")
    model_id: str | None = Field(default=None, alias="modelId")
    simulation: SimulationStateRead
    events: list[SimulationEventRead] = Field(default_factory=list)
    result: AnalysisResultRead | None = None
    summary: dict = Field(default_factory=dict)

    model_config = {"populate_by_name": True}
