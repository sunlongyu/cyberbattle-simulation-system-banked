from __future__ import annotations

import importlib.util

import pytest

from app.adapters.cyborg import MockCyborgAdapter, RealCyborgAdapter


def test_mock_adapter_reset_and_step() -> None:
    adapter = MockCyborgAdapter()
    scenario = {"id": "s1", "name": "mock-scenario", "parameters": {}, "topology": {}}
    model = {
        "id": "m1",
        "name": "MAPPO策略模型",
        "version": "v1",
        "runtimeConfig": {
            "algorithm": "MAPPO",
            "defenseStrength": 0.8,
            "deceptionDefenseBias": 0.82,
            "beliefSuppression": 0.2,
            "attackPressure": 0.26,
        },
        "metrics": {"epochs": 200},
    }

    state = adapter.reset("session-1", scenario, model)
    step = adapter.step("session-1", state)
    steps = [step]
    for _ in range(3):
        steps.append(adapter.step("session-1", state))
    beliefs = [item.attacker_belief for item in steps]

    assert state["backend"] == "mock"
    assert state["round"] == 4
    assert step.phase
    assert "attacker" in step.payoff
    assert "defender" in step.payoff
    assert step.defender_action == "蜜罐伪装"
    assert step.payoff["defender"] > step.payoff["attacker"]
    assert step.attack_success is False
    assert state["belief"] < 0.58
    assert state["cumulative_payoff"]["defender"] > state["cumulative_payoff"]["attacker"]
    assert sum(1 for item in steps if item.attack_success) <= 1
    assert min(beliefs) >= 0.12
    assert len(set(beliefs)) > 1


def test_mock_adapter_keeps_defender_advantage_but_not_zero_attack_success() -> None:
    adapter = MockCyborgAdapter()
    scenario = {"id": "s1", "name": "mock-scenario", "parameters": {}, "topology": {}}
    model = {
        "id": "m1",
        "name": "MAPPO策略模型",
        "version": "v1",
        "runtimeConfig": {
            "algorithm": "MAPPO",
            "defenseStrength": 0.824,
            "deceptionDefenseBias": 0.816,
            "beliefSuppression": 0.22,
            "attackPressure": 0.32,
        },
        "metrics": {"epochs": 1200},
    }

    state = adapter.reset("session-2", scenario, model)
    steps = [adapter.step("session-2", state) for _ in range(15)]
    attack_attempts = [item for item in steps if item.attack_attempted]
    attack_successes = [item for item in attack_attempts if item.attack_success]

    assert len(attack_attempts) >= 3
    assert len(attack_successes) >= 1
    assert len(attack_successes) < len(attack_attempts)
    assert state["cumulative_payoff"]["defender"] > state["cumulative_payoff"]["attacker"]


def test_real_adapter_extracts_success_state_and_shapes_outcome() -> None:
    adapter = RealCyborgAdapter()

    false_outcome = adapter._evaluate_real_outcome(
        observation={"success": "<TrinaryEnum.FALSE: 3>"},
        phase_name="impact",
        runtime_state={"belief": 0.42},
        attacker_action="ExploitRemoteService",
        defender_action=type("RetakeControl", (), {})(),
        raw_reward={"attacker": 9.0, "defender": -9.0},
    )
    true_outcome = adapter._evaluate_real_outcome(
        observation={"success": "<TrinaryEnum.TRUE: 1>"},
        phase_name="exploit",
        runtime_state={"belief": 0.42},
        attacker_action="ExploitRemoteService",
        defender_action=type("Sleep", (), {})(),
        raw_reward={"attacker": 8.0, "defender": -8.0},
    )

    assert adapter._extract_success_state({"success": "<TrinaryEnum.FALSE: 3>"}) == "false"
    assert adapter._extract_success_state({"success": "<TrinaryEnum.TRUE: 1>"}) == "true"
    assert adapter._extract_success_state({"success": "<TrinaryEnum.UNKNOWN: 2>"}) == "unknown"
    assert false_outcome["attackAttempted"] is True
    assert false_outcome["attackSuccess"] is False
    assert false_outcome["payoff"]["defender"] > false_outcome["payoff"]["attacker"]
    assert false_outcome["belief"] < 0.42
    assert true_outcome["attackSuccess"] is True
    assert true_outcome["payoff"]["attacker"] > true_outcome["payoff"]["defender"]
    assert true_outcome["belief"] > 0.42


def test_real_adapter_uses_policy_artifact_weights_for_host_defense_selection() -> None:
    adapter = RealCyborgAdapter()

    class Analyse:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    class Misinform:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    class Remove:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    class Sleep:
        def __init__(self):
            self.hostname = None

    action = adapter._select_mappo_host_defense_action(
        actor="Blue",
        session=0,
        hostnames=["ccs", "rtu1"],
        suspicious_hosts=["ccs"],
        policy_state={"analysed_hosts": [], "hardened_hosts": []},
        round_index=0,
        policy_model={
            "hostActionWeights": {
                "Analyse": {"base": 0.1, "suspicious_host": 0.2, "training_factor": 0.1},
                "Misinform": {"base": 0.2, "high_value_target": 0.3, "training_factor": 0.1},
                "Remove": {"base": 0.4, "suspicious_host": 0.8, "recent_attack_bonus": 0.5, "training_factor": 0.1},
                "Sleep": {"base": 0.01},
            },
            "scalers": {"trainingFactor": 0.8, "industrialFactor": 0.5, "topologyExposureFactor": 0.4},
        },
        analyse_cls=Analyse,
        remove_cls=Remove,
        restore_cls=None,
        misinform_cls=Misinform,
        decoy_cls=None,
        sleep_cls=Sleep,
    )

    assert type(action).__name__ == "Remove"
    assert action.hostname == "ccs"


def test_real_adapter_prefers_node_specific_rollout_policy_bias() -> None:
    adapter = RealCyborgAdapter()

    class Analyse:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    class Misinform:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    class Remove:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    action = adapter._select_mappo_host_defense_action(
        actor="Blue",
        session=0,
        hostnames=["ccs", "rtu1"],
        suspicious_hosts=[],
        policy_state={"analysed_hosts": [], "hardened_hosts": []},
        round_index=0,
        policy_model={
            "hostActionWeights": {
                "Analyse": {"base": 0.2},
                "Misinform": {"base": 0.2},
                "Remove": {"base": 0.2},
            },
            "rolloutSummary": {
                "checkpoint": {
                    "actionOrder": ["Analyse", "Misinform", "Remove"],
                    "actorW1": [
                        [0.0, 0.9, 0.0, 0.0, 0.6, 0.0, 0.8, 0.0, 0.0, 0.3],
                        [0.8, 0.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2],
                    ],
                    "actorB1": [0.0, 0.0],
                    "actorW2": [
                        [0.0, 0.0],
                        [1.0, -0.1],
                        [0.0, 0.0],
                    ],
                    "actorB2": [0.0, 0.0, 0.0],
                    "criticW1": [
                        [0.2] * 10,
                        [0.1] * 10,
                    ],
                    "criticB1": [0.0, 0.0],
                    "criticW2": [0.6, 0.2],
                    "criticB2": 0.0,
                },
                "nodePolicies": {
                    "rtu1": {
                        "compiledHostname": "rtu1",
                        "sourceZone": "operational",
                        "sourceType": "rtu",
                        "neighborDensity": 0.5,
                        "hasOtService": True,
                        "valueEstimate": 0.9,
                        "hostActionBias": {"Misinform": 1.2},
                    }
                }
            },
            "scalers": {"trainingFactor": 0.8, "industrialFactor": 0.5, "topologyExposureFactor": 0.4},
        },
        analyse_cls=Analyse,
        remove_cls=Remove,
        restore_cls=None,
        misinform_cls=Misinform,
        decoy_cls=None,
        sleep_cls=None,
    )

    assert type(action).__name__ == "Misinform"
    assert action.hostname == "rtu1"


def test_real_adapter_selects_attacker_action_from_artifact_policy() -> None:
    adapter = RealCyborgAdapter()

    class DiscoverRemoteSystems:
        def __init__(self, agent=None, session=None, subnet=None):
            self.subnet = subnet

    class DiscoverNetworkServices:
        def __init__(self, agent=None, session=None, ip_address=None):
            self.ip_address = ip_address

    class ExploitRemoteService:
        def __init__(self, agent=None, session=None, ip_address=None):
            self.ip_address = ip_address

    class PrivilegeEscalate:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    class Impact:
        def __init__(self, agent=None, session=None, hostname=None):
            self.hostname = hostname

    action = adapter._select_mappo_red_action(
        actor="Red",
        action_space={
            "session": {0: True},
            "subnet": {"10.0.0.0/24": True},
            "ip_address": {"10.0.0.10": True},
            "hostname": {"ccs": True, "rtu1": True},
            "action": {
                DiscoverRemoteSystems: True,
                DiscoverNetworkServices: True,
                ExploitRemoteService: True,
                PrivilegeEscalate: True,
                Impact: True,
            },
        },
        observation={"success": True},
        attacker_state={
            "round": 3,
            "scanned_subnets": ["10.0.0.0/24"],
            "scanned_ips": ["10.0.0.10"],
            "exploited_ips": ["10.0.0.10"],
            "escalated_hosts": [],
            "host_ip_map": {"rtu1": "10.0.0.10"},
            "last_host": None,
            "last_ip": None,
        },
        policy_model={
            "rolloutSummary": {
                "checkpoint": {
                    "attackStageOrder": ["recon", "exploit", "impact", "recovery"],
                    "actorHeads": {
                        "attacker": {
                            "W1": [
                                [0.0, 0.9, 0.0, 0.0, 0.8, 0.2, 0.8, 1.0, 0.2, 0.1],
                                [0.0, 1.0, 0.0, 0.0, 1.0, 0.2, 0.8, 1.0, 0.2, 0.1],
                            ],
                            "B1": [0.0, 0.0],
                            "W2": [
                                [0.0, 0.0],
                                [0.0, 0.0],
                                [1.2, 1.0],
                                [0.0, 0.0],
                            ],
                            "B2": [0.0, 0.0, 0.1, 0.0],
                        }
                    },
                },
                "nodePolicies": {
                    "rtu1": {
                        "compiledHostname": "rtu1",
                        "sourceZone": "operational",
                        "sourceType": "rtu",
                        "neighborDensity": 0.5,
                        "hasOtService": True,
                        "services": ["OTService"],
                        "valueEstimate": 0.9,
                    }
                },
            }
        },
    )

    assert type(action).__name__ in {"Impact", "PrivilegeEscalate"}


@pytest.mark.skipif(importlib.util.find_spec("CybORG") is None, reason="CybORG is not installed")
def test_real_adapter_drone_swarm_smoke() -> None:
    adapter = RealCyborgAdapter()
    scenario = {
        "id": "drone-1",
        "name": "Drone Swarm",
        "parameters": {
            "cyborg": {
                "scenario_generator": {
                    "path": "CybORG.Simulator.Scenarios:DroneSwarmScenarioGenerator",
                    "kwargs": {},
                },
                "environment": "sim",
                "controlled_agent": "blue_agent_0",
                "attacker_agent": "red_agent_0",
                "defender_agent": "blue_agent_0",
            }
        },
        "topology": {},
    }

    state = adapter.reset("session-real", scenario, None)
    step = adapter.step("session-real", state)

    assert state["backend"] == "cyborg"
    assert state["adapter"]["controlledAgent"] == "blue_agent_0"
    assert step.defender_action
    assert isinstance(step.payoff["attacker"], float)
    assert isinstance(step.payoff["defender"], float)
    assert step.metadata is not None
    assert "rawPayoff" in step.metadata
