from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.schemas.scenario import ScenarioCreate, ScenarioUpdate
from app.seed_data.templates import get_scenario_template, list_scenario_templates
from app.services.scenario_service import ScenarioService


def _make_db():
    engine = create_engine("sqlite:///:memory:", future=True)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def test_list_scenario_templates_contains_cyborg_seed() -> None:
    templates = list_scenario_templates()

    assert any(template.template_id == "cyborg_drone_swarm_scenario" for template in templates)
    assert get_scenario_template("cyborg_drone_swarm_scenario") is not None


def test_import_template_is_idempotent() -> None:
    db = _make_db()
    service = ScenarioService()

    first = service.import_template(db, "cyborg_drone_swarm_scenario")
    second = service.import_template(db, "cyborg_drone_swarm_scenario")

    assert first.id == second.id
    assert first.name == "默认内网/工控网络攻防场景"
    assert first.parameters["cyborg"]["scenario_generator"]["path"] == "CybORG.Simulator.Scenarios:FileReaderScenarioGenerator"
    assert first.parameters["cyborg"]["scenario_generator"]["kwargs"]["file_path"].endswith("Scenario2.yaml")
    assert first.parameters["cyborg"]["agents"]["Red"]["path"] == "CybORG.Agents:RedMeanderAgent"
    assert len(service.list(db)) == 1

    db.close()


def test_create_custom_topology_compiles_cyborg_scenario(tmp_path: Path) -> None:
    db = _make_db()
    service = ScenarioService()
    original_generated_dir = settings.generated_scenarios_dir
    original_source_path = settings.cyborg_source_path
    settings.generated_scenarios_dir = str(tmp_path / "generated")
    settings.cyborg_source_path = "/Users/sunlongyu/Documents/cyberbattle/vendor"

    try:
        scenario = service.create(
            db,
            ScenarioCreate(
                name="自定义工控编译场景",
                description="custom topology",
                parameters={"maxRounds": 12},
                topology={
                    "nodes": [
                        {"id": "ccs", "label": "调度中心", "type": "control-center", "zone": "core"},
                        {"id": "plc1", "label": "PLC-1", "type": "plc", "zone": "field"},
                        {"id": "hm1", "label": "蜜罐-1", "type": "honeypot", "zone": "dmz"},
                    ],
                    "links": [
                        {"id": "l1", "from": "ccs", "to": "plc1", "type": "control"},
                    ],
                },
                attackerConfig={"entryNodeId": "plc1"},
                defenseAssets=[{"type": "honeypot", "name": "蜜罐-1"}],
            ),
        )

        compiled = scenario.parameters["compiledTopology"]
        compiled_path = Path(compiled["compiledScenarioPath"])

        assert compiled["engine"] == "cyborg-scenario2-compiler"
        assert compiled_path.exists()
        assert len(compiled["nodeMappings"]) == 4
        assert len(compiled["linkMappings"]) == 1
        assert len(compiled["hostConnectivity"]) == 2
        assert len(compiled["serviceExposure"]) == 2
        assert any(item["compiledSubnet"] == "Operational" for item in compiled["nodeMappings"])
        assert any(item["subnet"] == "Enterprise" for item in compiled["subnetMappings"])
        assert compiled["linkMappings"][0]["allowedServices"] == ["OTService", "Modbus", "Telemetry"]
        assert compiled["hostConnectivity"][0]["allowedActions"] == ["observe", "control", "respond"]
        assert scenario.parameters["cyborg"]["scenario_generator"]["path"] == "CybORG.Simulator.Scenarios:FileReaderScenarioGenerator"
        assert scenario.parameters["cyborg"]["agents"]["Red"]["path"] == "CybORG.Agents:RedMeanderAgent"
        assert scenario.parameters["cyborg"]["scenario_generator"]["kwargs"]["file_path"] == str(compiled_path)

        updated = service.update(
            db,
            scenario,
            ScenarioUpdate(
                topology={
                    "nodes": [
                        {"id": "ccs", "label": "调度中心", "type": "control-center", "zone": "core"},
                        {"id": "user1", "label": "办公终端-1", "type": "workstation", "zone": "user"},
                    ],
                    "links": [],
                }
            ),
        )
        updated_path = Path(updated.parameters["compiledTopology"]["compiledScenarioPath"])
        assert updated_path.exists()
        assert updated_path == compiled_path

        service.delete(db, updated)
        assert not updated_path.exists()
    finally:
        settings.generated_scenarios_dir = original_generated_dir
        settings.cyborg_source_path = original_source_path
        db.close()
