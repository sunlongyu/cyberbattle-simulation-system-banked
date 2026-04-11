from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import configure_database
from app.main import app


def test_real_cyborg_template_start_and_step(tmp_path: Path) -> None:
    database_path = tmp_path / "integration.db"
    original_database_url = settings.database_url
    original_reports_dir = settings.reports_dir

    configure_database(f"sqlite:///{database_path}")
    settings.reports_dir = str(tmp_path / "reports")
    try:
        with TestClient(app) as client:
            db_health = client.get("/health/db")
            assert db_health.status_code == 200
            assert db_health.json()["status"] == "ok"

            runtime_health = client.get("/health/runtime")
            assert runtime_health.status_code == 200
            runtime_payload = runtime_health.json()
            assert runtime_payload["database"]["status"] == "ok"
            assert runtime_payload["simulationBackend"] == settings.simulation_backend
            assert runtime_payload["reportsDir"] == settings.reports_dir
            expected_backend = "cyborg" if runtime_payload["cyborg"]["available"] else "mock"

            system_status = client.get("/api/v1/system/status")
            assert system_status.status_code == 200
            system_payload = system_status.json()
            assert system_payload["databaseStatus"] == "ok"
            assert system_payload["counts"]["templates"] >= 1
            assert "默认内网/工控网络攻防场景" in system_payload["seededScenarioNames"]

            bootstrap = client.post("/api/v1/system/bootstrap")
            assert bootstrap.status_code == 200
            bootstrap_payload = bootstrap.json()
            assert "默认内网/工控网络攻防场景" in bootstrap_payload["importedTemplates"]
            assert bootstrap_payload["counts"]["scenarios"] >= 1

            templates_response = client.get("/api/v1/scenarios/templates")
            assert templates_response.status_code == 200
            template_ids = [item["templateId"] for item in templates_response.json()]
            assert "cyborg_drone_swarm_scenario" in template_ids

            scenarios_response = client.get("/api/v1/scenarios")
            assert scenarios_response.status_code == 200
            scenarios = scenarios_response.json()
            assert scenarios

            scenario = next(item for item in scenarios if item["name"] == "默认内网/工控网络攻防场景")

            imported_model = client.post(
                "/api/v1/models/import",
                json={
                    "name": "MAPPO策略模型",
                    "version": "v1",
                    "scenarioId": scenario["id"],
                    "notes": "integration test model",
                    "runtimeConfig": {"policyMode": "auto", "algorithm": "MAPPO"},
                },
            )
            assert imported_model.status_code == 201, imported_model.text
            model_payload = imported_model.json()

            placeholder_model = client.post(
                "/api/v1/models/import",
                json={
                    "name": "DQN-Defense",
                    "version": "v1",
                    "scenarioId": scenario["id"],
                    "notes": "frontend placeholder",
                    "runtimeConfig": {"algorithm": "DQN"},
                },
            )
            assert placeholder_model.status_code == 201, placeholder_model.text
            placeholder_payload = placeholder_model.json()
            assert placeholder_payload["status"] == "placeholder"

            unsupported_train = client.post(
                f"/api/v1/models/{placeholder_payload['id']}/train",
                json={
                    "scenarioId": scenario["id"],
                    "epochs": 20,
                    "learningRate": 0.001,
                    "notes": "should fail",
                    "runtimeConfig": {"algorithm": "DQN"},
                },
            )
            assert unsupported_train.status_code == 409

            trained_model = client.post(
                f"/api/v1/models/{model_payload['id']}/train",
                json={
                    "scenarioId": scenario["id"],
                    "epochs": 50,
                    "learningRate": 0.001,
                    "notes": "trained for integration test",
                    "runtimeConfig": {"policyMode": "auto", "algorithm": "MAPPO"},
                },
            )
            assert trained_model.status_code == 200, trained_model.text
            trained_payload = trained_model.json()
            assert trained_payload["metrics"]["policyType"] == "mappo_symmetric_shared_critic_actor_critic"

            active_model = client.post(f"/api/v1/models/{model_payload['id']}/activate")
            assert active_model.status_code == 200, active_model.text

            current_active_model = client.get("/api/v1/models/active")
            assert current_active_model.status_code == 200
            assert current_active_model.json()["id"] == model_payload["id"]

            model_overview = client.get("/api/v1/models/overview")
            assert model_overview.status_code == 200
            model_overview_payload = model_overview.json()
            assert model_overview_payload["activeModelId"] == model_payload["id"]
            assert model_overview_payload["counts"]["total"] >= 1
            assert any(item["id"] == model_payload["id"] for item in model_overview_payload["models"])

            evaluation_run = client.post(f"/api/v1/evaluations/models/{model_payload['id']}/population-tournament")
            assert evaluation_run.status_code == 201, evaluation_run.text
            evaluation_payload = evaluation_run.json()
            assert evaluation_payload["runType"] == "population_tournament"
            assert evaluation_payload["payload"]["schedule"]
            assert evaluation_payload["payload"]["rankings"]
            assert evaluation_payload["payload"]["historicalRankings"]
            assert evaluation_payload["payload"]["evaluationMatrix"]["cells"]

            evaluation_get = client.get(f"/api/v1/evaluations/{evaluation_payload['id']}")
            assert evaluation_get.status_code == 200
            assert evaluation_get.json()["id"] == evaluation_payload["id"]

            evaluation_overview = client.get("/api/v1/evaluations/overview")
            assert evaluation_overview.status_code == 200
            overview_payload = evaluation_overview.json()
            assert overview_payload["latestRunId"] == evaluation_payload["id"]
            assert overview_payload["counts"]["completed"] >= 1
            assert any(item["id"] == evaluation_payload["id"] for item in overview_payload["runs"])

            demo_run = client.post(
                "/api/v1/system/demo-run",
                json={"scenarioId": scenario["id"], "steps": 2, "generateReport": True},
            )
            assert demo_run.status_code == 200, demo_run.text
            demo_payload = demo_run.json()
            assert demo_payload["scenarioId"] == scenario["id"]
            assert demo_payload["modelId"] == model_payload["id"]
            assert demo_payload["simulation"]["currentRound"] == 2
            assert demo_payload["result"] is not None
            assert demo_payload["summary"]["stepsExecuted"] == 2
            assert demo_payload["summary"]["reportGenerated"] is True
            assert demo_payload["summary"]["simulationStatus"] == "completed"

            start_response = client.post(
                "/api/v1/simulation/start",
                json={"scenarioId": scenario["id"], "modelId": None},
            )
            assert start_response.status_code == 201, start_response.text
            simulation = start_response.json()
            assert simulation["runtimeState"]["backend"] == expected_backend
            assert simulation["modelId"] == model_payload["id"]
            assert simulation["scenarioName"] == "默认内网/工控网络攻防场景"
            assert simulation["modelName"] == "MAPPO策略模型"
            assert simulation["runtimeState"]["model"]["name"] == "MAPPO策略模型"

            step_response = client.post(f"/api/v1/simulation/{simulation['id']}/step")
            assert step_response.status_code == 200, step_response.text
            step_payload = step_response.json()
            assert step_payload["simulation"]["currentRound"] == 1
            assert step_payload["latestEvents"]
            assert "payoff" in step_payload["simulation"]["runtimeState"]["lastStep"]
            assert step_payload["simulation"]["runtimeState"]["beliefHistory"]
            assert step_payload["simulation"]["runtimeState"]["rewardHistory"]
            assert step_payload["simulation"]["runtimeState"]["strategyHistory"]

            simulations_response = client.get("/api/v1/simulation")
            assert simulations_response.status_code == 200
            simulations_payload = simulations_response.json()
            assert any(item["id"] == simulation["id"] for item in simulations_payload)
            assert any(item["scenarioName"] == "默认内网/工控网络攻防场景" for item in simulations_payload)

            overview_response = client.get("/api/v1/simulation/overview")
            assert overview_response.status_code == 200
            overview_payload = overview_response.json()
            assert overview_payload["activeSimulationId"] == simulation["id"]
            assert overview_payload["counts"]["sessions"] >= 1
            assert any(item["id"] == simulation["id"] for item in overview_payload["simulations"])

            report_response = client.post(f"/api/v1/results/{simulation['id']}/report")
            assert report_response.status_code == 201, report_response.text
            report_payload = report_response.json()
            assert report_payload["metrics"]["beliefCurve"]
            assert report_payload["metrics"]["rewardCurve"]
            assert "attacker" in report_payload["metrics"]["strategyDistribution"]
            assert report_payload["metrics"]["attackSuccessRate"]["total"] in {0, 1}
            assert Path(report_payload["reportPath"]).exists()

            completed_state_response = client.get(f"/api/v1/simulation/{simulation['id']}/state")
            assert completed_state_response.status_code == 200
            assert completed_state_response.json()["status"] == "completed"

            report_content_response = client.get(f"/api/v1/results/{report_payload['id']}/report-content")
            assert report_content_response.status_code == 200, report_content_response.text
            report_content = report_content_response.json()
            assert "Simulation Report" in report_content["content"]
            assert simulation["id"] in report_content["content"]
            assert "MAPPO策略模型" in report_content["content"]

            result_overview = client.get("/api/v1/results/overview")
            assert result_overview.status_code == 200
            result_overview_payload = result_overview.json()
            assert result_overview_payload["latestResultId"] == report_payload["id"]
            assert result_overview_payload["counts"]["total"] >= 1
            assert any(item["id"] == report_payload["id"] for item in result_overview_payload["results"])
            assert any(item["modelName"] == "MAPPO策略模型" for item in result_overview_payload["results"])

            report_file = Path(report_payload["reportPath"])
            original_content = report_file.read_text(encoding="utf-8")
            report_file.unlink()
            assert not report_file.exists()

            regenerate_response = client.post(f"/api/v1/results/{report_payload['id']}/regenerate")
            assert regenerate_response.status_code == 200, regenerate_response.text
            regenerate_payload = regenerate_response.json()
            assert Path(regenerate_payload["reportPath"]).exists()

            regenerated_content = Path(regenerate_payload["reportPath"]).read_text(encoding="utf-8")
            assert "Simulation Report" in regenerated_content
            assert simulation["id"] in regenerated_content
            assert "Summary Metrics" in regenerated_content
    finally:
        configure_database(original_database_url)
        settings.reports_dir = original_reports_dir
