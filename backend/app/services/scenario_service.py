from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.scenario import Scenario
from app.schemas.scenario import ScenarioCreate, ScenarioUpdate
from app.services.scenario_compiler import ScenarioCompiler
from app.seed_data.templates import ScenarioTemplate, get_scenario_template, list_scenario_templates


class ScenarioService:
    def __init__(self) -> None:
        self.compiler = ScenarioCompiler()

    def _find_matching_seed(self, db: Session, template_payload: dict) -> Scenario | None:
        by_name = (
            db.query(Scenario)
            .filter(Scenario.name == template_payload["name"])
            .order_by(Scenario.updated_at.desc())
            .first()
        )
        if by_name is not None:
            return by_name

        cyborg_config = template_payload.get("parameters", {}).get("cyborg", {})
        generator_path = cyborg_config.get("scenario_generator", {}).get("path")
        if not generator_path:
            return None

        scenarios = db.query(Scenario).order_by(Scenario.updated_at.desc()).all()
        for scenario in scenarios:
            existing_generator = (
                scenario.parameters.get("cyborg", {})
                .get("scenario_generator", {})
                .get("path")
            )
            if existing_generator == generator_path:
                return scenario
        return None

    def list(self, db: Session) -> list[Scenario]:
        return db.query(Scenario).order_by(Scenario.updated_at.desc()).all()

    def get(self, db: Session, scenario_id: str) -> Scenario | None:
        return db.get(Scenario, scenario_id)

    def create(self, db: Session, payload: ScenarioCreate) -> Scenario:
        scenario = Scenario(
            name=payload.name,
            description=payload.description,
            parameters=payload.parameters,
            topology=payload.topology,
            attacker_config=payload.attacker_config,
            defense_assets=payload.defense_assets,
        )
        db.add(scenario)
        db.commit()
        db.refresh(scenario)
        if payload.topology.get("nodes"):
            compiled_parameters, _ = self.compiler.compile(
                scenario_id=scenario.id,
                name=scenario.name,
                topology=scenario.topology,
                parameters=scenario.parameters,
                attacker_config=scenario.attacker_config,
                defense_assets=scenario.defense_assets,
            )
            scenario.parameters = compiled_parameters
            db.add(scenario)
            db.commit()
            db.refresh(scenario)
        return scenario

    def list_templates(self) -> list[ScenarioTemplate]:
        return list_scenario_templates()

    def import_template(self, db: Session, template_id: str) -> Scenario:
        template = get_scenario_template(template_id)
        if template is None:
            raise ValueError(f"Unknown scenario template '{template_id}'")

        existing = self._find_matching_seed(db, template.payload)
        if existing is not None:
            existing.name = template.payload["name"]
            existing.description = template.payload.get("description", "")
            existing.parameters = template.payload.get("parameters", {})
            existing.topology = template.payload.get("topology", {})
            existing.attacker_config = template.payload.get("attackerConfig", {})
            existing.defense_assets = template.payload.get("defenseAssets", [])
            db.add(existing)
            db.commit()
            db.refresh(existing)
            return existing

        payload = ScenarioCreate.model_validate(template.payload)
        return self.create(db, payload)

    def ensure_seed_templates(self, db: Session) -> list[Scenario]:
        scenarios: list[Scenario] = []
        for template in self.list_templates():
            scenarios.append(self.import_template(db, template.template_id))
        return scenarios

    def update(self, db: Session, scenario: Scenario, payload: ScenarioUpdate) -> Scenario:
        previous_parameters = dict(scenario.parameters or {})
        for field, value in payload.model_dump(exclude_unset=True, by_alias=False).items():
            setattr(scenario, field, value)
        if scenario.topology.get("nodes"):
            compiled_parameters, _ = self.compiler.compile(
                scenario_id=scenario.id,
                name=scenario.name,
                topology=scenario.topology,
                parameters=scenario.parameters,
                attacker_config=scenario.attacker_config,
                defense_assets=scenario.defense_assets,
            )
            scenario.parameters = compiled_parameters
        else:
            self.compiler.cleanup(previous_parameters)
        db.add(scenario)
        db.commit()
        db.refresh(scenario)
        return scenario

    def delete(self, db: Session, scenario: Scenario) -> None:
        self.compiler.cleanup(scenario.parameters or {})
        db.delete(scenario)
        db.commit()
