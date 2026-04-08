from pydantic import BaseModel, Field


class SystemCountsRead(BaseModel):
    scenarios: int
    templates: int
    models: int
    simulations: int
    results: int


class SystemStatusRead(BaseModel):
    ready: bool
    database_status: str = Field(alias="databaseStatus")
    simulation_backend: str = Field(alias="simulationBackend")
    cyborg_available: bool = Field(alias="cyborgAvailable")
    seeded_scenario_names: list[str] = Field(default_factory=list, alias="seededScenarioNames")
    counts: SystemCountsRead
    notes: list[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class SystemBootstrapRead(BaseModel):
    imported_templates: list[str] = Field(default_factory=list, alias="importedTemplates")
    scenario_ids: list[str] = Field(default_factory=list, alias="scenarioIds")
    counts: SystemCountsRead

    model_config = {"populate_by_name": True}
