from datetime import datetime

from pydantic import BaseModel, Field


class EvaluationRunRead(BaseModel):
    id: str
    strategy_model_id: str = Field(alias="modelId")
    model_name: str = Field(default="", alias="modelName")
    scenario_id: str | None = Field(default=None, alias="scenarioId")
    scenario_name: str = Field(default="", alias="scenarioName")
    run_type: str = Field(alias="runType")
    status: str
    payload: dict = Field(default_factory=dict)
    created_at: datetime | None = Field(default=None, alias="createdAt")
    completed_at: datetime | None = Field(default=None, alias="completedAt")

    model_config = {"from_attributes": True, "populate_by_name": True}


class EvaluationOverviewRead(BaseModel):
    latest_run_id: str | None = Field(default=None, alias="latestRunId")
    counts: dict = Field(default_factory=dict)
    runs: list[EvaluationRunRead] = Field(default_factory=list)

    model_config = {"populate_by_name": True}
