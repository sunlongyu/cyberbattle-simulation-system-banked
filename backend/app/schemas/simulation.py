from datetime import datetime

from pydantic import BaseModel, Field


class SimulationStartRequest(BaseModel):
    scenario_id: str = Field(alias="scenarioId")
    model_id: str | None = Field(default=None, alias="modelId")

    model_config = {"populate_by_name": True}


class SimulationEventRead(BaseModel):
    id: str
    actor: str
    level: str
    message: str
    round_index: int = Field(alias="roundIndex")
    event_time: datetime | None = Field(default=None, alias="eventTime")

    model_config = {"from_attributes": True, "populate_by_name": True}


class SimulationStateRead(BaseModel):
    id: str
    scenario_id: str = Field(alias="scenarioId")
    scenario_name: str = Field(default="", alias="scenarioName")
    strategy_model_id: str | None = Field(default=None, alias="modelId")
    model_name: str = Field(default="", alias="modelName")
    status: str
    current_round: int = Field(alias="currentRound")
    phase: str
    runtime_state: dict = Field(default_factory=dict, alias="runtimeState")

    model_config = {"from_attributes": True, "populate_by_name": True}


class SimulationControlResponse(BaseModel):
    simulation: SimulationStateRead
    latest_events: list[SimulationEventRead] = Field(default_factory=list, alias="latestEvents")

    model_config = {"populate_by_name": True}


class SimulationSummaryRead(BaseModel):
    id: str
    scenario_id: str = Field(alias="scenarioId")
    scenario_name: str = Field(default="", alias="scenarioName")
    strategy_model_id: str | None = Field(default=None, alias="modelId")
    model_name: str = Field(default="", alias="modelName")
    status: str
    current_round: int = Field(alias="currentRound")
    phase: str
    updated_at: datetime | None = Field(default=None, alias="updatedAt")

    model_config = {"from_attributes": True, "populate_by_name": True}


class AnalysisResultRead(BaseModel):
    id: str
    scenario_id: str = Field(alias="scenarioId")
    scenario_name: str = Field(default="", alias="scenarioName")
    strategy_model_id: str | None = Field(default=None, alias="modelId")
    model_name: str = Field(default="", alias="modelName")
    metrics: dict = Field(default_factory=dict)
    report_path: str = Field(default="", alias="reportPath")
    completed_at: datetime | None = Field(default=None, alias="completedAt")

    model_config = {"from_attributes": True, "populate_by_name": True}


class AnalysisReportRead(BaseModel):
    result_id: str = Field(alias="resultId")
    report_path: str = Field(alias="reportPath")
    content: str

    model_config = {"populate_by_name": True}


class SimulationOverviewRead(BaseModel):
    active_simulation_id: str | None = Field(default=None, alias="activeSimulationId")
    latest_result_id: str | None = Field(default=None, alias="latestResultId")
    counts: dict = Field(default_factory=dict)
    simulations: list[SimulationSummaryRead] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class ResultOverviewRead(BaseModel):
    latest_result_id: str | None = Field(default=None, alias="latestResultId")
    counts: dict = Field(default_factory=dict)
    results: list[AnalysisResultRead] = Field(default_factory=list)

    model_config = {"populate_by_name": True}
