from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.models.scenario import Scenario
from app.models.strategy_model import StrategyModel
from app.schemas.strategy_model import StrategyModelTrainRequest
from app.services.model_service import ModelService


def _make_db():
    engine = create_engine("sqlite:///:memory:", future=True)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def test_train_writes_policy_model_into_artifact(tmp_path: Path) -> None:
    db = _make_db()
    original_artifacts_dir = settings.model_artifacts_dir
    settings.model_artifacts_dir = str(tmp_path / "artifacts")
    try:
        scenario = Scenario(
            name="训练场景",
            description="",
            parameters={
                "compiledTopology": {
                    "nodeMappings": [
                        {"sourceNodeId": "ccs", "sourceZone": "core"},
                        {"sourceNodeId": "rtu1", "sourceZone": "operational"},
                    ],
                    "hostConnectivity": [
                        {"sourceNodeId": "ccs", "targetNodeId": "rtu1"},
                        {"sourceNodeId": "rtu1", "targetNodeId": "ccs"},
                    ],
                    "serviceExposure": [
                        {"nodeId": "ccs", "services": ["OTService"]},
                        {"nodeId": "rtu1", "services": ["OTService"]},
                    ],
                }
            },
            topology={},
            attacker_config={},
            defense_assets=[],
        )
        db.add(scenario)
        db.commit()
        db.refresh(scenario)

        model = StrategyModel(
            name="MAPPO策略模型",
            version="v1",
            status="untrained",
            scenario_id=scenario.id,
            scene=scenario.name,
            runtime_config={"algorithm": "MAPPO"},
        )
        db.add(model)
        db.commit()
        db.refresh(model)

        trained = ModelService().train(
            db,
            model,
            StrategyModelTrainRequest(
                scenarioId=scenario.id,
                epochs=60,
                learningRate=0.001,
                runtimeConfig={"algorithm": "MAPPO"},
            ),
        )

        artifact = json.loads(Path(trained.artifact_path).read_text(encoding="utf-8"))
        assert artifact["policyModel"]["type"] == "mappo_symmetric_shared_critic_actor_critic"
        assert "Analyse" in artifact["policyModel"]["hostActionWeights"]
        assert artifact["policyModel"]["topologyBias"]["industrialServiceRatio"] > 0
        assert artifact["policyModel"]["version"] == "v8-mappo-symmetric-selfplay"
        assert artifact["policyModel"]["rolloutSummary"]["entryNodeId"] in {"ccs", "rtu1"}
        assert "ccs" in artifact["policyModel"]["rolloutSummary"]["nodePolicies"]
        assert artifact["policyModel"]["rolloutSummary"]["nodePolicies"]["ccs"]["hostActionBias"]["Remove"] > 0
        assert isinstance(artifact["policyModel"]["rolloutSummary"]["nodePolicies"]["ccs"]["valueEstimate"], float)
        assert artifact["policyModel"]["rolloutSummary"]["trainingTrace"]
        assert artifact["policyModel"]["rolloutSummary"]["checkpoint"]["featureNames"]
        assert artifact["policyModel"]["rolloutSummary"]["checkpoint"]["criticFeatureNames"]
        assert artifact["policyModel"]["rolloutSummary"]["checkpoint"]["actionOrder"] == ["Analyse", "Misinform", "Remove", "DecoyApache", "Restore", "Sleep"]
        assert artifact["policyModel"]["rolloutSummary"]["checkpoint"]["attackStageOrder"] == ["recon", "exploit", "impact", "recovery"]
        assert artifact["policyModel"]["rolloutSummary"]["checkpoint"]["hiddenSize"] == 12
        assert "defender" in artifact["policyModel"]["rolloutSummary"]["checkpoint"]["actorHeads"]
        assert "attacker" in artifact["policyModel"]["rolloutSummary"]["checkpoint"]["actorHeads"]
        assert len(artifact["policyModel"]["rolloutSummary"]["checkpoint"]["actorHeads"]["defender"]["W1"]) == 12
        assert len(artifact["policyModel"]["rolloutSummary"]["checkpoint"]["actorHeads"]["defender"]["W2"]) == 6
        assert len(artifact["policyModel"]["rolloutSummary"]["checkpoint"]["actorHeads"]["attacker"]["W2"]) == 4
        assert len(artifact["policyModel"]["rolloutSummary"]["checkpoint"]["criticW1"]) == 12
        assert len(artifact["policyModel"]["rolloutSummary"]["checkpoint"]["criticW2"]) == 12
        assert artifact["policyModel"]["rolloutSummary"]["checkpoint"]["batchSize"] == 4
        assert artifact["policyModel"]["rolloutSummary"]["optimizer"]["objective"] == "mappo_symmetric_shared_critic_ppo"
        assert artifact["policyModel"]["rolloutSummary"]["optimizer"]["clipEpsilon"] == 0.2
        assert artifact["policyModel"]["rolloutSummary"]["optimizer"]["gaeLambda"] == 0.95
        assert artifact["policyModel"]["rolloutSummary"]["optimizer"]["criticMode"] == "centralized"
        assert artifact["policyModel"]["rolloutSummary"]["optimizer"]["trainingRegime"] == "symmetric_self_play"
        assert artifact["policyModel"]["rolloutSummary"]["optimizer"]["opponentSampling"] == "snapshot_pool"
        assert artifact["policyModel"]["rolloutSummary"]["selfPlay"]["snapshotInterval"] == 2
        assert artifact["policyModel"]["rolloutSummary"]["selfPlay"]["replayWindow"] == 12
        assert artifact["policyModel"]["rolloutSummary"]["selfPlay"]["populationSnapshots"]
        assert artifact["policyModel"]["rolloutSummary"]["selfPlay"]["populationSnapshots"][-1]["snapshotId"] == "current"
        evaluation_matrix = artifact["policyModel"]["rolloutSummary"]["selfPlay"]["evaluationMatrix"]
        assert evaluation_matrix["rows"]
        assert evaluation_matrix["columns"]
        assert evaluation_matrix["cells"]
        assert any(cell["defenderSnapshotId"] == "current" for cell in evaluation_matrix["cells"])
        assert trained.metrics["policyType"] == "mappo_symmetric_shared_critic_actor_critic"
        assert 0.0 <= trained.metrics["attackSuccessRate"] <= 100.0
        trace_sample = artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]["trace"][0]
        assert "tdError" in trace_sample
        assert "advantage" in trace_sample
        assert "rawAdvantage" in trace_sample
        assert "return" in trace_sample
        assert "attackerAdvantage" in trace_sample
        assert "rawAttackerAdvantage" in trace_sample
        assert "attackerReturn" in trace_sample
        assert "oldValueEstimate" in trace_sample
        assert "oldProbabilities" in trace_sample
        assert "oldAttackProbabilities" in trace_sample
        assert "policyLoss" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "attackerPolicyLoss" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "valueLoss" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "entropy" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "clipFraction" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "attackerClipFraction" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "replayBufferSize" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "defenderSource" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert "attackerSource" in artifact["policyModel"]["rolloutSummary"]["trainingTrace"][0]
        assert isinstance(artifact["policyModel"]["rolloutSummary"]["averageEpisodeReward"], float)
        assert 0.0 <= artifact["policyModel"]["rolloutSummary"]["defenseSuccessRate"] <= 1.0
        assert 0.0 <= artifact["policyModel"]["rolloutSummary"]["attackSuccessRate"] <= 1.0
    finally:
        settings.model_artifacts_dir = original_artifacts_dir
        db.close()


def test_train_uses_fallback_topology_for_builtin_scenario(tmp_path: Path) -> None:
    db = _make_db()
    original_artifacts_dir = settings.model_artifacts_dir
    settings.model_artifacts_dir = str(tmp_path / "artifacts")
    try:
        scenario = Scenario(
            name="默认内网/工控网络攻防场景",
            description="",
            parameters={
                "cyborg": {
                    "scenario_generator": {
                        "path": "CybORG.Simulator.Scenarios:FileReaderScenarioGenerator",
                        "kwargs": {"file_path": "${CYBORG_SOURCE_PATH}/CybORG/Simulator/Scenarios/scenario_files/Scenario2.yaml"},
                    }
                }
            },
            topology={"nodes": [], "links": []},
            attacker_config={},
            defense_assets=[],
        )
        db.add(scenario)
        db.commit()
        db.refresh(scenario)

        model = StrategyModel(
            name="MAPPO策略模型",
            version="v1",
            status="untrained",
            scenario_id=scenario.id,
            scene=scenario.name,
            runtime_config={"algorithm": "MAPPO"},
        )
        db.add(model)
        db.commit()
        db.refresh(model)

        trained = ModelService().train(
            db,
            model,
            StrategyModelTrainRequest(
                scenarioId=scenario.id,
                epochs=80,
                learningRate=0.001,
                runtimeConfig={"algorithm": "MAPPO"},
            ),
        )

        artifact = json.loads(Path(trained.artifact_path).read_text(encoding="utf-8"))
        rollout_summary = artifact["policyModel"]["rolloutSummary"]
        assert rollout_summary["attackPaths"]
        assert rollout_summary["averageEpisodeReward"] > 0
        assert rollout_summary["defenseSuccessRate"] > 0
        assert "Enterprise0" in rollout_summary["nodePolicies"]
        assert rollout_summary["nodePolicies"]["Op_Host0"]["hasOtService"] is True
    finally:
        settings.model_artifacts_dir = original_artifacts_dir
        db.close()
