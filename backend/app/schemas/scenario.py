from datetime import datetime

from pydantic import BaseModel, Field


class ScenarioBase(BaseModel):
    name: str
    description: str = ""
    parameters: dict = Field(default_factory=dict)
    topology: dict = Field(default_factory=dict)
    attacker_config: dict = Field(default_factory=dict, alias="attackerConfig")
    defense_assets: list = Field(default_factory=list, alias="defenseAssets")

    model_config = {"populate_by_name": True}


class ScenarioCreate(ScenarioBase):
    pass


class ScenarioUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    parameters: dict | None = None
    topology: dict | None = None
    attacker_config: dict | None = Field(default=None, alias="attackerConfig")
    defense_assets: list | None = Field(default=None, alias="defenseAssets")

    model_config = {"populate_by_name": True}


class ScenarioRead(ScenarioBase):
    id: str
    updated_at: datetime | None = Field(default=None, alias="updatedAt")

    model_config = {"from_attributes": True, "populate_by_name": True}


class ScenarioTemplateRead(BaseModel):
    template_id: str = Field(alias="templateId")
    name: str
    description: str = ""

    model_config = {"populate_by_name": True}
