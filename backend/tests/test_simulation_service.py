from __future__ import annotations

from types import SimpleNamespace

from app.services.simulation_service import SimulationService


def test_record_step_metrics_maps_compiled_hostnames_back_to_source_nodes() -> None:
    service = SimulationService()
    runtime_state = {
        "round": 1,
        "belief": 0.4,
        "cumulative_payoff": {"attacker": 0.2, "defender": 0.8},
        "scenario": {
            "id": "scenario-1",
            "name": "custom",
            "parameters": {
                "compiledTopology": {
                    "compiledScenarioPath": "/tmp/custom.yaml",
                    "nodeMappings": [
                        {
                            "sourceNodeId": "ccs",
                            "sourceLabel": "控制中心",
                            "sourceType": "control-center",
                            "sourceZone": "core",
                            "compiledHostname": "ccs",
                            "compiledSubnet": "Enterprise",
                        },
                        {
                            "sourceNodeId": "rtu1",
                            "sourceLabel": "RTU-1",
                            "sourceType": "rtu",
                            "sourceZone": "operational",
                            "compiledHostname": "rtu1",
                            "compiledSubnet": "Operational",
                        },
                    ],
                    "linkMappings": [{"fromNodeId": "ccs", "toNodeId": "rtu1"}],
                    "hostConnectivity": [
                        {"sourceNodeId": "ccs", "targetNodeId": "rtu1", "allowedServices": ["OTService"]},
                        {"sourceNodeId": "rtu1", "targetNodeId": "ccs", "allowedServices": ["OTService"]},
                    ],
                    "serviceExposure": [
                        {"nodeId": "ccs", "services": ["OTService"]},
                        {"nodeId": "rtu1", "services": ["OTService"]},
                    ],
                    "subnetMappings": [{"subnet": "Enterprise", "hosts": ["ccs"]}],
                }
            },
        },
        "lastObservation": {
            "ccs": {"Interface": []},
            "success": "<TrinaryEnum.FALSE: 3>",
        },
        "beliefHistory": [],
        "rewardHistory": [],
        "strategyHistory": [],
        "eventHistory": [],
        "successHistory": [],
    }
    step_result = SimpleNamespace(
        attacker_action="ExploitRemoteService ccs",
        defender_action="Analyse ccs",
        attacker_belief=0.31,
        payoff={"attacker": -0.1, "defender": 0.4},
        events=[{"actor": "system", "level": "info", "message": "Blue analysed ccs and blocked rtu1"}],
        signal="blocked",
        metadata={"rawPayoff": {"attacker": 1.0, "defender": -1.0}, "successState": "false"},
        attack_attempted=True,
        attack_success=False,
    )

    updated = service._record_step_metrics(runtime_state, step_result)
    result_metrics = service._build_result_metrics(SimpleNamespace(runtime_state=updated))

    strategy_entry = updated["strategyHistory"][0]
    assert strategy_entry["attackerTargets"][0]["sourceNodeId"] == "ccs"
    assert strategy_entry["attackerTargets"][0]["inferredFrom"] == "explicit_hostname"
    assert strategy_entry["attackerTargets"][0]["confidence"] == 1.0
    assert strategy_entry["defenderTargets"][0]["compiledHostname"] == "ccs"
    assert updated["eventHistory"][0]["targets"][0]["sourceNodeId"] == "ccs"
    assert updated["eventHistory"][0]["targets"][1]["sourceNodeId"] == "rtu1"
    assert updated["rewardHistory"][0]["observationNodes"][0]["sourceNodeId"] == "ccs"
    assert updated["topologyContext"]["compiledScenarioPath"] == "/tmp/custom.yaml"
    node_states = {item["sourceNodeId"]: item for item in updated["topologyNodeStates"]}
    assert node_states["ccs"]["currentStatus"] == "analyzed"
    assert node_states["ccs"]["flags"]["observed"] is True
    assert node_states["ccs"]["flags"]["attacked"] is True
    assert node_states["ccs"]["flags"]["analyzed"] is True
    assert node_states["ccs"]["latestDefenderAction"] == "Analyse ccs"
    assert node_states["ccs"]["riskScore"] > 0
    assert node_states["ccs"]["confidence"] == 1.0
    assert node_states["ccs"]["inferredFrom"] == "explicit_hostname"
    assert node_states["ccs"]["neighborNodeIds"] == ["rtu1"]
    assert node_states["ccs"]["exposedServices"] == ["OTService"]
    assert [item["category"] for item in node_states["ccs"]["timeline"]] == ["attacker", "defender", "event", "observation"]
    assert node_states["rtu1"]["lastEvent"] == "Blue analysed ccs and blocked rtu1"
    assert node_states["rtu1"]["timeline"][0]["category"] == "event"
    assert result_metrics["compiledTopology"]["nodeMappings"][0]["sourceNodeId"] == "ccs"
    assert result_metrics["topologyActionTrace"][0]["defenderTargets"][0]["sourceNodeId"] == "ccs"
    assert result_metrics["topologyEventTrace"][0]["targets"][1]["sourceNodeId"] == "rtu1"
    assert result_metrics["topologyNodeStates"][0]["sourceNodeId"] in {"ccs", "rtu1"}
    assert any(item["riskScore"] > 0 for item in result_metrics["topologyNodeStates"])
    assert result_metrics["compiledTopology"]["hostConnectivity"][0]["sourceNodeId"] == "ccs"


def test_infer_attacker_targets_from_entry_node_and_connectivity_when_action_only_contains_ip() -> None:
    service = SimulationService()
    runtime_state = {
        "round": 1,
        "scenario": {
            "id": "scenario-2",
            "name": "custom",
            "attackerConfig": {"entryNodeId": "hm1"},
            "parameters": {
                "compiledTopology": {
                    "nodeMappings": [
                        {
                            "sourceNodeId": "ccs",
                            "sourceLabel": "控制中心",
                            "sourceType": "control-center",
                            "sourceZone": "core",
                            "compiledHostname": "ccs",
                            "compiledSubnet": "Enterprise",
                        },
                        {
                            "sourceNodeId": "rtu1",
                            "sourceLabel": "RTU-1",
                            "sourceType": "rtu",
                            "sourceZone": "operational",
                            "compiledHostname": "rtu1",
                            "compiledSubnet": "Operational",
                        },
                        {
                            "sourceNodeId": "hm1",
                            "sourceLabel": "操作员站",
                            "sourceType": "workstation",
                            "sourceZone": "user",
                            "compiledHostname": "hm1",
                            "compiledSubnet": "User",
                        },
                    ],
                    "hostConnectivity": [
                        {"sourceNodeId": "hm1", "targetNodeId": "ccs"},
                        {"sourceNodeId": "ccs", "targetNodeId": "rtu1"},
                    ],
                }
            },
        },
        "strategyHistory": [],
    }

    inferred = service._infer_attacker_targets(runtime_state, "DiscoverNetworkServices 10.0.175.33")

    assert inferred[0]["sourceNodeId"] == "ccs"
    assert inferred[0]["inferredFrom"] == "entry_connectivity"
    assert inferred[0]["confidence"] == 0.72
