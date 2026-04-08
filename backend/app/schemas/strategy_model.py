from datetime import datetime

from pydantic import BaseModel, Field


class StrategyModelCreate(BaseModel):
    name: str
    version: str = "v1"
    scenario_id: str | None = Field(default=None, alias="scenarioId")
    notes: str = ""
    runtime_config: dict = Field(default_factory=dict, alias="runtimeConfig")

    model_config = {"populate_by_name": True}


class StrategyModelTrainRequest(BaseModel):
    scenario_id: str = Field(alias="scenarioId")
    epochs: int = 1200
    learning_rate: float = Field(default=0.0005, alias="learningRate")
    notes: str = ""
    runtime_config: dict = Field(default_factory=dict, alias="runtimeConfig")

    model_config = {"populate_by_name": True}


class StrategyModelRead(BaseModel):
    id: str
    name: str
    version: str
    status: str
    scene: str
    scenario_id: str | None = Field(default=None, alias="scenarioId")
    metrics: dict = Field(default_factory=dict)
    notes: str = ""
    runtime_config: dict = Field(default_factory=dict, alias="runtimeConfig")
    artifact_path: str = Field(default="", alias="artifactPath")
    last_trained_at: datetime | None = Field(default=None, alias="lastTrainedAt")

    model_config = {"from_attributes": True, "populate_by_name": True}


class StrategyModelActivateResponse(BaseModel):
    id: str
    status: str


class StrategyModelOverviewRead(BaseModel):
    active_model_id: str | None = Field(default=None, alias="activeModelId")
    counts: dict = Field(default_factory=dict)
    models: list[StrategyModelRead] = Field(default_factory=list)

    model_config = {"populate_by_name": True}
