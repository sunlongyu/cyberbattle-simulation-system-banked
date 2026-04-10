from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.scenario import Scenario
from app.models.strategy_model import StrategyModel
from app.schemas.strategy_model import StrategyModelCreate, StrategyModelTrainRequest


class ModelService:
    supported_algorithm = "MAPPO"
    action_names = ["Analyse", "Misinform", "Remove", "DecoyApache", "Restore", "Sleep"]
    attack_stage_names = ["recon", "exploit", "impact", "recovery"]

    def _fallback_compiled_topology(self, scenario: Scenario | None) -> dict:
        if scenario is None or not isinstance(scenario.parameters, dict):
            return {}
        cyborg_config = scenario.parameters.get("cyborg", {})
        if not isinstance(cyborg_config, dict):
            return {}
        generator = cyborg_config.get("scenario_generator", {})
        kwargs = generator.get("kwargs", {}) if isinstance(generator, dict) else {}
        file_path = str(kwargs.get("file_path", "")).strip()
        if "Scenario2.yaml" not in file_path:
            return {}
        nodes = [
            ("Enterprise0", "core", "control-center", ["OTService", "Telemetry"]),
            ("Op_Host0", "operational", "rtu", ["OTService", "Telemetry"]),
            ("Op_Host1", "operational", "ics", ["OTService", "Telemetry"]),
            ("User0", "user", "workstation", ["SMB", "Telemetry"]),
            ("User1", "user", "workstation", ["SMB", "Telemetry"]),
            ("User2", "user", "workstation", ["SMB", "Telemetry"]),
            ("User3", "user", "workstation", ["SMB", "Telemetry"]),
            ("User4", "user", "workstation", ["SMB", "Telemetry"]),
        ]
        node_mappings = [
            {
                "sourceNodeId": node_id,
                "sourceLabel": node_id,
                "compiledHostname": node_id,
                "compiledSubnet": "Enterprise" if zone == "core" else ("Operational" if zone == "operational" else "User"),
                "sourceZone": zone,
                "sourceType": node_type,
            }
            for node_id, zone, node_type, _ in nodes
        ]
        edges = [
            ("User0", "Enterprise0", "management"),
            ("User1", "Enterprise0", "management"),
            ("User2", "Enterprise0", "management"),
            ("User3", "Enterprise0", "management"),
            ("User4", "Enterprise0", "management"),
            ("Enterprise0", "Op_Host0", "industrial"),
            ("Enterprise0", "Op_Host1", "industrial"),
            ("Op_Host0", "Enterprise0", "industrial"),
            ("Op_Host1", "Enterprise0", "industrial"),
        ]
        host_connectivity = [
            {
                "sourceNodeId": source,
                "targetNodeId": target,
                "allowedServices": ["OTService", "Telemetry"] if link_type == "industrial" else ["SSH", "SMB", "Telemetry"],
                "allowedActions": ["control", "respond"] if link_type == "industrial" else ["observe", "lateral_move"],
                "linkType": link_type,
            }
            for source, target, link_type in edges
        ]
        service_exposure = [{"nodeId": node_id, "services": services} for node_id, _, _, services in nodes]
        return {
            "nodeMappings": node_mappings,
            "hostConnectivity": host_connectivity,
            "serviceExposure": service_exposure,
        }

    def _compiled_topology(self, scenario: Scenario | None) -> dict:
        if scenario is None:
            return {}
        parameters = scenario.parameters if isinstance(scenario.parameters, dict) else {}
        compiled = parameters.get("compiledTopology", {}) if isinstance(parameters, dict) else {}
        if isinstance(compiled, dict) and compiled.get("nodeMappings"):
            return compiled
        return self._fallback_compiled_topology(scenario)

    def _build_mappo_runtime_profile(self, epochs: int, runtime_config: dict) -> dict:
        defender_win_rate = min(0.86, 0.68 + epochs / 1000 * 0.12)
        deception_bias = min(0.9, 0.72 + epochs / 1000 * 0.08)
        belief_suppression = min(0.32, 0.16 + epochs / 1000 * 0.05)
        attack_pressure = max(0.18, 0.38 - epochs / 1000 * 0.05)
        return {
            **runtime_config,
            "algorithm": self.supported_algorithm,
            "policyMode": runtime_config.get("policyMode", "trained_mappo_rollout"),
            "defenseStrength": round(defender_win_rate, 4),
            "deceptionDefenseBias": round(deception_bias, 4),
            "beliefSuppression": round(belief_suppression, 4),
            "attackPressure": round(attack_pressure, 4),
            "trainedEpochs": epochs,
        }

    def _node_mapping_index(self, compiled: dict) -> dict[str, dict]:
        return {
            str(item.get("sourceNodeId", "")): item
            for item in compiled.get("nodeMappings", [])
            if isinstance(item, dict) and str(item.get("sourceNodeId", ""))
        }

    def _connectivity_index(self, compiled: dict) -> dict[str, list[str]]:
        adjacency: dict[str, list[str]] = {}
        for edge in compiled.get("hostConnectivity", []):
            if not isinstance(edge, dict):
                continue
            source = str(edge.get("sourceNodeId", ""))
            target = str(edge.get("targetNodeId", ""))
            if not source or not target:
                continue
            adjacency.setdefault(source, [])
            if target not in adjacency[source]:
                adjacency[source].append(target)
        return adjacency

    def _feature_vector(self, node_mapping: dict, adjacency: dict[str, list[str]], compiled: dict, current_target: str, phase_index: int) -> list[float]:
        node_id = str(node_mapping.get("sourceNodeId", ""))
        node_type = str(node_mapping.get("sourceType", "")).lower()
        zone = str(node_mapping.get("sourceZone", "")).lower()
        exposed_services = [
            item for item in compiled.get("serviceExposure", [])
            if isinstance(item, dict) and str(item.get("nodeId", "")) == node_id
        ]
        service_names = [str(service) for item in exposed_services for service in item.get("services", [])]
        return [
            1.0 if zone == "core" else 0.0,
            1.0 if zone == "operational" else 0.0,
            1.0 if zone == "user" else 0.0,
            1.0 if node_type in {"control-center", "scada"} else 0.0,
            1.0 if node_type in {"rtu", "plc", "ics"} else 0.0,
            min(1.0, len(adjacency.get(node_id, [])) / 4),
            1.0 if "OTService" in service_names else 0.0,
            1.0 if current_target == node_id else 0.0,
            min(1.0, phase_index / 4),
            1.0,
        ]

    def _critic_feature_vector(self, local_features: list[float], compiled: dict) -> list[float]:
        node_mappings = [item for item in compiled.get("nodeMappings", []) if isinstance(item, dict)]
        host_connectivity = [item for item in compiled.get("hostConnectivity", []) if isinstance(item, dict)]
        service_exposure = [item for item in compiled.get("serviceExposure", []) if isinstance(item, dict)]
        global_features = [
            round(sum(1 for item in node_mappings if str(item.get("sourceZone", "")).lower() == "core") / max(len(node_mappings), 1), 4),
            round(sum(1 for item in node_mappings if str(item.get("sourceZone", "")).lower() == "operational") / max(len(node_mappings), 1), 4),
            round(len(host_connectivity) / max(len(node_mappings), 1), 4),
            round(sum(1 for item in service_exposure if "OTService" in list(item.get("services", []))) / max(len(service_exposure), 1), 4),
        ]
        return list(local_features) + global_features

    def _init_head(self, rng: random.Random, input_size: int, hidden_size: int, output_size: int) -> dict:
        return {
            "W1": [[round(rng.uniform(-0.12, 0.12), 5) for _ in range(input_size)] for _ in range(hidden_size)],
            "B1": [round(rng.uniform(-0.02, 0.02), 5) for _ in range(hidden_size)],
            "W2": [[round(rng.uniform(-0.12, 0.12), 5) for _ in range(hidden_size)] for _ in range(output_size)],
            "B2": [round(rng.uniform(-0.02, 0.02), 5) for _ in range(output_size)],
        }

    def _init_checkpoint(self, seed: int) -> dict:
        rng = random.Random(seed)
        hidden_size = 12
        actor_feature_names = [
            "zone_core",
            "zone_operational",
            "zone_user",
            "type_control",
            "type_operational_asset",
            "neighbor_density",
            "has_ot_service",
            "is_current_target",
            "phase_progress",
            "bias",
        ]
        critic_feature_names = actor_feature_names + [
            "global_core_ratio",
            "global_operational_ratio",
            "global_edge_density",
            "global_industrial_ratio",
        ]
        return {
            "featureNames": actor_feature_names,
            "criticFeatureNames": critic_feature_names,
            "actionOrder": list(self.action_names),
            "attackStageOrder": list(self.attack_stage_names),
            "hiddenSize": hidden_size,
            "actorHeads": {
                "defender": self._init_head(rng, len(actor_feature_names), hidden_size, len(self.action_names)),
                "attacker": self._init_head(rng, len(actor_feature_names), hidden_size, len(self.attack_stage_names)),
            },
            "criticW1": [[round(rng.uniform(-0.12, 0.12), 5) for _ in range(len(critic_feature_names))] for _ in range(hidden_size)],
            "criticB1": [round(rng.uniform(-0.02, 0.02), 5) for _ in range(hidden_size)],
            "criticW2": [round(rng.uniform(-0.12, 0.12), 5) for _ in range(hidden_size)],
            "criticB2": round(rng.uniform(-0.02, 0.02), 5),
            "batchSize": 4,
        }

    def _dot(self, left: list[float], right: list[float]) -> float:
        return sum(a * b for a, b in zip(left, right))

    def _tanh(self, value: float) -> float:
        return math.tanh(value)

    def _forward_actor(self, head: dict, features: list[float]) -> tuple[list[float], list[float]]:
        hidden: list[float] = []
        for weights, bias in zip(head.get("W1", []), head.get("B1", [])):
            preactivation = self._dot([float(item) for item in weights], features) + float(bias)
            hidden.append(self._tanh(preactivation))
        logits: list[float] = []
        for weights, bias in zip(head.get("W2", []), head.get("B2", [])):
            logits.append(self._dot([float(item) for item in weights], hidden) + float(bias))
        return hidden, logits

    def _forward_critic(self, checkpoint: dict, features: list[float]) -> tuple[list[float], float]:
        hidden: list[float] = []
        for weights, bias in zip(checkpoint.get("criticW1", []), checkpoint.get("criticB1", [])):
            preactivation = self._dot([float(item) for item in weights], features) + float(bias)
            hidden.append(self._tanh(preactivation))
        value = self._dot([float(item) for item in checkpoint.get("criticW2", [])], hidden) + float(checkpoint.get("criticB2", 0.0) or 0.0)
        return hidden, value

    def _stable_softmax_list(self, values: list[float]) -> list[float]:
        if not values:
            return []
        max_value = max(values)
        exp_values = [math.exp(value - max_value) for value in values]
        total = sum(exp_values) or 1.0
        return [item / total for item in exp_values]

    def _sample_action_index(self, rng: random.Random, probabilities: list[float]) -> int:
        threshold = rng.random()
        cumulative = 0.0
        for index, probability in enumerate(probabilities):
            cumulative += probability
            if threshold <= cumulative:
                return index
        return max(0, len(probabilities) - 1)

    def _clip(self, value: float, low: float, high: float) -> float:
        return max(low, min(high, value))

    def _normalize_advantages(self, values: list[float]) -> list[float]:
        if not values:
            return []
        mean = sum(values) / len(values)
        variance = sum((item - mean) ** 2 for item in values) / len(values)
        std = math.sqrt(max(variance, 1e-8))
        return [(item - mean) / std for item in values]

    def _compute_gae(self, rewards: list[float], values: list[float], next_values: list[float], gamma: float, gae_lambda: float) -> tuple[list[float], list[float]]:
        advantages = [0.0 for _ in rewards]
        returns = [0.0 for _ in rewards]
        gae = 0.0
        for index in range(len(rewards) - 1, -1, -1):
            delta = rewards[index] + gamma * next_values[index] - values[index]
            gae = delta + gamma * gae_lambda * gae
            advantages[index] = gae
            returns[index] = gae + values[index]
        return advantages, returns

    def _init_actor_grads(self, head: dict) -> dict:
        return {
            "W1": [[0.0 for _ in row] for row in head.get("W1", [])],
            "B1": [0.0 for _ in head.get("B1", [])],
            "W2": [[0.0 for _ in row] for row in head.get("W2", [])],
            "B2": [0.0 for _ in head.get("B2", [])],
        }

    def _init_critic_grads(self, checkpoint: dict) -> dict:
        return {
            "criticW1": [[0.0 for _ in row] for row in checkpoint.get("criticW1", [])],
            "criticB1": [0.0 for _ in checkpoint.get("criticB1", [])],
            "criticW2": [0.0 for _ in checkpoint.get("criticW2", [])],
            "criticB2": 0.0,
        }

    def _copy_head(self, head: dict) -> dict:
        return {
            "W1": [[float(value) for value in row] for row in head.get("W1", [])],
            "B1": [float(value) for value in head.get("B1", [])],
            "W2": [[float(value) for value in row] for row in head.get("W2", [])],
            "B2": [float(value) for value in head.get("B2", [])],
        }

    def _sample_snapshot_head(self, rng: random.Random, pool: list[dict], head_name: str, fallback_head: dict) -> tuple[dict, str]:
        if not pool:
            return self._copy_head(fallback_head), "current"
        snapshot = rng.choice(pool)
        head = snapshot.get(head_name)
        if isinstance(head, dict):
            return self._copy_head(head), f"snapshot:{snapshot.get('episode', 'unknown')}"
        return self._copy_head(fallback_head), "current"

    def _argmax_index(self, values: list[float]) -> int:
        if not values:
            return 0
        best_index = 0
        best_value = values[0]
        for index, value in enumerate(values[1:], start=1):
            if value > best_value:
                best_index = index
                best_value = value
        return best_index

    def _evaluate_snapshot_pair(
        self,
        *,
        compiled: dict,
        node_index: dict[str, dict],
        adjacency: dict[str, list[str]],
        node_policies: dict[str, dict],
        attack_paths: list[list[str]],
        defender_head: dict,
        attacker_head: dict,
        checkpoint: dict,
    ) -> dict:
        action_names = list(self.action_names)
        path_sequence = attack_paths or [[]]
        defender_reward_total = 0.0
        attacker_reward_total = 0.0
        defense_successes = 0
        attack_successes = 0
        steps = 0
        for phase_index, path in enumerate(path_sequence):
            current_target = str(path[-1] if path else "")
            node_policy = node_policies.get(current_target)
            node_mapping = node_index.get(current_target)
            if node_policy is None or node_mapping is None:
                continue
            actor_features = self._feature_vector(node_mapping, adjacency, compiled, current_target, phase_index)
            _, defender_logits_raw = self._forward_actor(defender_head, actor_features)
            _, attacker_logits_raw = self._forward_actor(attacker_head, actor_features)

            defender_logits: list[float] = []
            for action_index, action_name in enumerate(action_names):
                heuristic = self._rollout_action_feature_score(
                    node_policy=node_policy,
                    node_mapping=node_mapping,
                    current_target=current_target,
                    action_name=action_name,
                    phase_index=phase_index,
                )
                defender_logits.append(float(defender_logits_raw[action_index]) + heuristic)
            chosen_action = action_names[self._argmax_index(defender_logits)]

            attacker_logits: list[float] = []
            for stage_index, stage_name in enumerate(self.attack_stage_names):
                heuristic = self._rollout_attack_stage_score(
                    node_policy=node_policy,
                    node_mapping=node_mapping,
                    stage_name=stage_name,
                    phase_index=phase_index,
                )
                attacker_logits.append(float(attacker_logits_raw[stage_index]) + heuristic)
            chosen_attack_stage = self.attack_stage_names[self._argmax_index(attacker_logits)]
            defender_reward, attacker_reward, defense_success, attack_success = self._resolve_dual_rollout_outcome(
                defender_action=chosen_action,
                attacker_stage=chosen_attack_stage,
                node_policy=node_policy,
                node_mapping=node_mapping,
                phase_index=phase_index,
            )
            defender_reward_total += defender_reward
            attacker_reward_total += attacker_reward
            defense_successes += 1 if defense_success else 0
            attack_successes += 1 if attack_success else 0
            steps += 1

        critic_values: list[float] = []
        for node_id, node_mapping in node_index.items():
            actor_features = self._feature_vector(node_mapping, adjacency, compiled, node_id, 0)
            critic_features = self._critic_feature_vector(actor_features, compiled)
            _, value_estimate = self._forward_critic(checkpoint, critic_features)
            critic_values.append(float(value_estimate))

        return {
            "steps": steps,
            "averageDefenderReward": round(defender_reward_total / max(steps, 1), 4),
            "averageAttackerReward": round(attacker_reward_total / max(steps, 1), 4),
            "defenseSuccessRate": round(defense_successes / max(steps, 1), 4),
            "attackSuccessRate": round(attack_successes / max(steps, 1), 4),
            "averageCriticValue": round(sum(critic_values) / max(len(critic_values), 1), 4),
        }

    def _build_population_evaluation_matrix(
        self,
        *,
        compiled: dict,
        node_index: dict[str, dict],
        adjacency: dict[str, list[str]],
        node_policies: dict[str, dict],
        attack_paths: list[list[str]],
        checkpoint: dict,
        snapshots: list[dict],
        defender_head: dict,
        attacker_head: dict,
    ) -> tuple[list[dict], dict]:
        population_snapshots = list(snapshots) + [
            {
                "snapshotId": "current",
                "episode": "current",
                "defender": self._copy_head(defender_head),
                "attacker": self._copy_head(attacker_head),
                "averageReward": None,
            }
        ]
        population_summary = [
            {
                "snapshotId": str(snapshot.get("snapshotId", f"snapshot_{index}")),
                "episode": snapshot.get("episode"),
                "averageReward": snapshot.get("averageReward"),
                "defenseSuccessRate": snapshot.get("defenseSuccessRate"),
                "attackSuccessRate": snapshot.get("attackSuccessRate"),
            }
            for index, snapshot in enumerate(population_snapshots)
        ]
        rows = [str(snapshot["snapshotId"]) for snapshot in population_summary]
        columns = list(rows)
        cells: list[dict] = []
        for defender_snapshot in population_snapshots:
            for attacker_snapshot in population_snapshots:
                pair_metrics = self._evaluate_snapshot_pair(
                    compiled=compiled,
                    node_index=node_index,
                    adjacency=adjacency,
                    node_policies=node_policies,
                    attack_paths=attack_paths,
                    defender_head=defender_snapshot["defender"],
                    attacker_head=attacker_snapshot["attacker"],
                    checkpoint=checkpoint,
                )
                cells.append(
                    {
                        "defenderSnapshotId": str(defender_snapshot["snapshotId"]),
                        "attackerSnapshotId": str(attacker_snapshot["snapshotId"]),
                        **pair_metrics,
                    }
                )
        return population_summary, {"rows": rows, "columns": columns, "cells": cells}

    def _accumulate_actor_gradients(
        self,
        gradients: dict,
        head: dict,
        features: list[float],
        hidden: list[float],
        probabilities: list[float],
        chosen_index: int,
        advantage: float,
    ) -> None:
        logit_gradients: list[float] = []
        for action_index, probability in enumerate(probabilities):
            baseline = 1.0 if action_index == chosen_index else 0.0
            logit_gradients.append(advantage * (baseline - probability))
        hidden_gradients = [0.0 for _ in hidden]
        for action_index, logit_gradient in enumerate(logit_gradients):
            gradients["B2"][action_index] += logit_gradient
            for hidden_index, hidden_value in enumerate(hidden):
                gradients["W2"][action_index][hidden_index] += logit_gradient * hidden_value
                hidden_gradients[hidden_index] += logit_gradient * float(head["W2"][action_index][hidden_index])
        for hidden_index, hidden_gradient in enumerate(hidden_gradients):
            preactivation_gradient = hidden_gradient * (1.0 - hidden[hidden_index] ** 2)
            gradients["B1"][hidden_index] += preactivation_gradient
            for feature_index, feature_value in enumerate(features):
                gradients["W1"][hidden_index][feature_index] += preactivation_gradient * feature_value

    def _accumulate_supervised_actor_gradients(
        self,
        gradients: dict,
        head: dict,
        features: list[float],
        hidden: list[float],
        probabilities: list[float],
        target_index: int,
        scale: float,
    ) -> None:
        output_gradients: list[float] = []
        for index, probability in enumerate(probabilities):
            target = 1.0 if index == target_index else 0.0
            output_gradients.append(scale * (target - probability))
        hidden_gradients = [0.0 for _ in hidden]
        for output_index, output_gradient in enumerate(output_gradients):
            gradients["B2"][output_index] += output_gradient
            for hidden_index, hidden_value in enumerate(hidden):
                gradients["W2"][output_index][hidden_index] += output_gradient * hidden_value
                hidden_gradients[hidden_index] += output_gradient * float(head["W2"][output_index][hidden_index])
        for hidden_index, hidden_gradient in enumerate(hidden_gradients):
            preactivation_gradient = hidden_gradient * (1.0 - hidden[hidden_index] ** 2)
            gradients["B1"][hidden_index] += preactivation_gradient
            for feature_index, feature_value in enumerate(features):
                gradients["W1"][hidden_index][feature_index] += preactivation_gradient * feature_value

    def _accumulate_critic_gradients(
        self,
        gradients: dict,
        checkpoint: dict,
        features: list[float],
        hidden: list[float],
        td_error: float,
    ) -> None:
        gradients["criticB2"] += td_error
        hidden_gradients = [0.0 for _ in hidden]
        for hidden_index, hidden_value in enumerate(hidden):
            gradients["criticW2"][hidden_index] += td_error * hidden_value
            hidden_gradients[hidden_index] = td_error * float(checkpoint["criticW2"][hidden_index])
        for hidden_index, hidden_gradient in enumerate(hidden_gradients):
            preactivation_gradient = hidden_gradient * (1.0 - hidden[hidden_index] ** 2)
            gradients["criticB1"][hidden_index] += preactivation_gradient
            for feature_index, feature_value in enumerate(features):
                gradients["criticW1"][hidden_index][feature_index] += preactivation_gradient * feature_value

    def _apply_actor_gradients(self, head: dict, gradients: dict, step_size: float, batch_count: int) -> None:
        scale = step_size / max(batch_count, 1)
        for hidden_index, row in enumerate(head.get("W1", [])):
            for feature_index, _ in enumerate(row):
                head["W1"][hidden_index][feature_index] = round(
                    float(head["W1"][hidden_index][feature_index]) + scale * gradients["W1"][hidden_index][feature_index],
                    5,
                )
            head["B1"][hidden_index] = round(
                float(head["B1"][hidden_index]) + scale * gradients["B1"][hidden_index],
                5,
            )
        for action_index, row in enumerate(head.get("W2", [])):
            for hidden_index, _ in enumerate(row):
                head["W2"][action_index][hidden_index] = round(
                    float(head["W2"][action_index][hidden_index]) + scale * gradients["W2"][action_index][hidden_index],
                    5,
                )
            head["B2"][action_index] = round(
                float(head["B2"][action_index]) + scale * gradients["B2"][action_index],
                5,
            )

    def _apply_critic_gradients(self, checkpoint: dict, gradients: dict, step_size: float, batch_count: int) -> None:
        scale = step_size / max(batch_count, 1)
        for hidden_index, row in enumerate(checkpoint.get("criticW1", [])):
            for feature_index, _ in enumerate(row):
                checkpoint["criticW1"][hidden_index][feature_index] = round(
                    float(checkpoint["criticW1"][hidden_index][feature_index]) + scale * gradients["criticW1"][hidden_index][feature_index],
                    5,
                )
            checkpoint["criticB1"][hidden_index] = round(
                float(checkpoint["criticB1"][hidden_index]) + scale * gradients["criticB1"][hidden_index],
                5,
            )
        for hidden_index, _ in enumerate(checkpoint.get("criticW2", [])):
            checkpoint["criticW2"][hidden_index] = round(
                float(checkpoint["criticW2"][hidden_index]) + scale * gradients["criticW2"][hidden_index],
                5,
            )
        checkpoint["criticB2"] = round(float(checkpoint.get("criticB2", 0.0) or 0.0) + scale * gradients["criticB2"], 5)

    def _simulate_rollout_summary(self, scenario: Scenario | None, epochs: int) -> dict:
        compiled = self._compiled_topology(scenario)
        node_index = self._node_mapping_index(compiled)
        adjacency = self._connectivity_index(compiled)
        attacker_config = scenario.attacker_config if scenario is not None and isinstance(scenario.attacker_config, dict) else {}
        entry_node_id = str(attacker_config.get("entryNodeId") or attacker_config.get("sourceNodeId") or "").strip()
        if not entry_node_id or entry_node_id not in node_index:
            entry_node_id = next(iter(node_index.keys()), "")

        attack_paths: list[list[str]] = []
        frontier = [entry_node_id] if entry_node_id else []
        visited: set[str] = set()
        while frontier:
            current = frontier.pop(0)
            if current in visited:
                continue
            visited.add(current)
            neighbors = adjacency.get(current, [])
            for target in neighbors:
                attack_paths.append([current, target])
                if target not in visited:
                    frontier.append(target)

        rollout_episodes = max(3, min(12, epochs // 20 or 1))
        node_policies: dict[str, dict] = {}
        for node_id, mapping in node_index.items():
            zone = str(mapping.get("sourceZone", "")).lower()
            node_type = str(mapping.get("sourceType", "")).lower()
            on_attack_path = any(node_id in path for path in attack_paths)
            exposed_services = [
                item for item in compiled.get("serviceExposure", [])
                if isinstance(item, dict) and str(item.get("nodeId", "")) == node_id
            ]
            service_names = [service for item in exposed_services for service in item.get("services", [])]
            industrial_bonus = 1.0 if "OTService" in service_names or node_type in {"rtu", "plc", "ics"} else 0.0
            high_value = 1.0 if zone in {"core", "operational"} or node_type in {"control-center", "scada", "rtu", "plc", "ics"} else 0.0
            attack_pressure = 1.0 if on_attack_path else 0.35
            node_policies[node_id] = {
                "compiledHostname": str(mapping.get("compiledHostname", node_id)),
                "sourceZone": zone,
                "sourceType": node_type,
                "neighborDensity": round(min(1.0, len(adjacency.get(node_id, [])) / 4), 4),
                "hasOtService": industrial_bonus > 0,
                "services": list(service_names),
                "valueEstimate": round(0.35 + 0.25 * high_value + 0.2 * attack_pressure + 0.1 * industrial_bonus, 4),
                "hostActionBias": {
                    "Analyse": round(0.2 + 0.35 * attack_pressure + 0.1 * high_value, 4),
                    "Misinform": round(0.16 + 0.28 * high_value + 0.22 * industrial_bonus, 4),
                    "Remove": round(0.12 + 0.4 * attack_pressure + 0.18 * high_value, 4),
                    "DecoyApache": round(0.1 + 0.24 * high_value + 0.14 * (1.0 if len(adjacency.get(node_id, [])) > 1 else 0.0), 4),
                    "Restore": round(0.08 + 0.32 * attack_pressure, 4),
                    "Sleep": 0.04,
                },
                "attackerStageBias": {
                    "recon": round(0.18 + 0.22 * attack_pressure + 0.08 * industrial_bonus, 4),
                    "exploit": round(0.22 + 0.28 * attack_pressure + 0.12 * high_value, 4),
                    "impact": round(0.24 + 0.32 * high_value + 0.14 * industrial_bonus, 4),
                    "recovery": round(0.16 + 0.18 * attack_pressure + 0.08 * industrial_bonus, 4),
                },
            }

        return {
            "episodes": rollout_episodes,
            "entryNodeId": entry_node_id,
            "attackPaths": attack_paths,
            "nodePolicies": node_policies,
        }

    def _softmax(self, scores: dict[str, float]) -> dict[str, float]:
        if not scores:
            return {}
        max_score = max(scores.values())
        exp_scores = {key: math.exp(value - max_score) for key, value in scores.items()}
        total = sum(exp_scores.values()) or 1.0
        return {key: value / total for key, value in exp_scores.items()}

    def _sample_action(self, rng: random.Random, probabilities: dict[str, float]) -> str:
        threshold = rng.random()
        cumulative = 0.0
        for action_name, probability in probabilities.items():
            cumulative += probability
            if threshold <= cumulative:
                return action_name
        return next(iter(probabilities.keys()))

    def _rollout_action_feature_score(self, node_policy: dict, node_mapping: dict, current_target: str, action_name: str, phase_index: int) -> float:
        host_bias = node_policy.get("hostActionBias", {})
        score = float(host_bias.get(action_name, 0.0) or 0.0)
        node_type = str(node_mapping.get("sourceType", "")).lower()
        zone = str(node_mapping.get("sourceZone", "")).lower()
        high_value = node_type in {"control-center", "scada", "rtu", "plc", "ics"} or zone in {"core", "operational"}
        if action_name == "Analyse":
            score += 0.18 if phase_index == 0 else 0.05
        elif action_name == "Misinform":
            score += 0.16 if high_value else 0.04
        elif action_name == "Remove":
            score += 0.22 if phase_index >= 1 else -0.05
        elif action_name == "DecoyApache":
            score += 0.12 if current_target == str(node_mapping.get("sourceNodeId", "")) else 0.02
        elif action_name == "Restore":
            score += 0.18 if phase_index >= 2 else -0.04
        return round(score, 4)

    def _rollout_reward(self, action_name: str, node_mapping: dict, phase_index: int) -> tuple[float, bool]:
        node_type = str(node_mapping.get("sourceType", "")).lower()
        zone = str(node_mapping.get("sourceZone", "")).lower()
        high_value = node_type in {"control-center", "scada", "rtu", "plc", "ics"} or zone in {"core", "operational"}
        if action_name == "Analyse":
            reward = 0.52 if phase_index == 0 else 0.22
            success = phase_index == 0
        elif action_name == "Misinform":
            reward = 0.62 if high_value else 0.3
            success = True
        elif action_name == "Remove":
            reward = 0.74 if phase_index >= 1 else 0.08
            success = phase_index >= 1
        elif action_name == "DecoyApache":
            reward = 0.48 if high_value else 0.2
            success = high_value
        elif action_name == "Restore":
            reward = 0.58 if phase_index >= 2 else 0.1
            success = phase_index >= 2
        else:
            reward = -0.06
            success = False
        return round(reward, 4), success

    def _rollout_attack_stage_score(self, node_policy: dict, node_mapping: dict, stage_name: str, phase_index: int) -> float:
        stage_bias = node_policy.get("attackerStageBias", {}) if isinstance(node_policy, dict) else {}
        score = float(stage_bias.get(stage_name, 0.0) or 0.0)
        node_type = str(node_mapping.get("sourceType", "")).lower()
        zone = str(node_mapping.get("sourceZone", "")).lower()
        high_value = node_type in {"control-center", "scada", "rtu", "plc", "ics"} or zone in {"core", "operational"}
        industrial_target = node_type in {"rtu", "plc", "ics"} or bool(node_policy.get("hasOtService"))
        if stage_name == "recon":
            score += 0.2 if phase_index == 0 else 0.08
        elif stage_name == "exploit":
            score += 0.22 if phase_index >= 1 else 0.06
        elif stage_name == "impact":
            score += 0.3 if high_value else 0.1
            score += 0.12 if industrial_target else 0.0
        elif stage_name == "recovery":
            score += 0.16 if phase_index >= 2 else 0.06
        return round(score, 4)

    def _resolve_dual_rollout_outcome(
        self,
        defender_action: str,
        attacker_stage: str,
        node_policy: dict,
        node_mapping: dict,
        phase_index: int,
    ) -> tuple[float, float, bool, bool]:
        defender_reward_base, defender_local_success = self._rollout_reward(defender_action, node_mapping, phase_index)
        node_type = str(node_mapping.get("sourceType", "")).lower()
        zone = str(node_mapping.get("sourceZone", "")).lower()
        high_value = node_type in {"control-center", "scada", "rtu", "plc", "ics"} or zone in {"core", "operational"}
        industrial_target = node_type in {"rtu", "plc", "ics"} or bool(node_policy.get("hasOtService"))
        attacker_base = {
            "recon": 0.24,
            "exploit": 0.46,
            "impact": 0.66,
            "recovery": 0.32,
        }.get(attacker_stage, 0.1)
        attacker_base += 0.16 if high_value else 0.0
        attacker_base += 0.12 if industrial_target else 0.0
        counter_map = {
            "recon": {"Analyse", "Misinform"},
            "exploit": {"Remove", "DecoyApache", "Restore"},
            "impact": {"Remove", "Restore", "Misinform"},
            "recovery": {"Analyse", "DecoyApache", "Restore"},
        }
        partial_counter_map = {
            "recon": {"DecoyApache"},
            "exploit": {"Analyse", "Misinform"},
            "impact": {"Analyse", "DecoyApache"},
            "recovery": {"Remove", "Misinform"},
        }
        counter_strength = 0.0
        if defender_action in counter_map.get(attacker_stage, set()):
            counter_strength = 0.56 + (0.12 if high_value else 0.0) + (0.08 if industrial_target else 0.0)
        elif defender_action in partial_counter_map.get(attacker_stage, set()):
            counter_strength = 0.24 + (0.08 if high_value else 0.0)
        attack_margin = attacker_base - counter_strength
        attack_success = attack_margin > 0.18
        attacker_reward = attacker_base - counter_strength + (0.22 if attack_success else -0.16)
        defender_reward = defender_reward_base + (0.34 if not attack_success else -0.22) + (0.1 if defender_local_success else 0.0)
        defender_success = defender_local_success or not attack_success
        return round(defender_reward, 4), round(attacker_reward, 4), defender_success, attack_success

    def _train_rollout_policy(self, scenario: Scenario | None, epochs: int, learning_rate: float) -> dict:
        rollout_summary = self._simulate_rollout_summary(scenario, epochs)
        compiled = self._compiled_topology(scenario)
        node_index = self._node_mapping_index(compiled)
        adjacency = self._connectivity_index(compiled)
        node_policies = rollout_summary.get("nodePolicies", {})
        attack_paths = list(rollout_summary.get("attackPaths", []))
        episodes = int(rollout_summary.get("episodes", 1) or 1)
        seed = 7
        if scenario is not None and isinstance(scenario.parameters, dict):
            seed = int(scenario.parameters.get("seed", 7) or 7)
        rng = random.Random(seed + epochs)
        action_names = list(self.action_names)
        training_trace: list[dict] = []
        total_reward = 0.0
        successful_defenses = 0
        successful_attacks = 0
        total_steps = 0
        gamma = 0.92
        gae_lambda = 0.95
        critic_step_size = learning_rate * 0.7
        checkpoint = self._init_checkpoint(seed + epochs)
        batch_size = int(checkpoint.get("batchSize", 4) or 4)
        ppo_epochs = 3
        clip_epsilon = 0.2
        entropy_coefficient = 0.02
        value_coefficient = 0.6
        defender_head = checkpoint.get("actorHeads", {}).get("defender", {})
        attacker_head = checkpoint.get("actorHeads", {}).get("attacker", {})
        snapshot_interval = 2
        opponent_pool_limit = 4
        replay_window = batch_size * 3
        opponent_pool: list[dict] = []
        trajectory_buffer: list[dict] = []

        for episode_index in range(episodes):
            episode_reward = 0.0
            episode_trace: list[dict] = []
            path_sequence = attack_paths or [[rollout_summary.get("entryNodeId", "")]]
            rollout_buffer: list[dict] = []
            behavior_defender_head, defender_source = self._sample_snapshot_head(rng, opponent_pool, "defender", defender_head)
            behavior_attacker_head, attacker_source = self._sample_snapshot_head(rng, opponent_pool, "attacker", attacker_head)
            for phase_index, path in enumerate(path_sequence):
                current_target = str(path[-1] if path else rollout_summary.get("entryNodeId", ""))
                node_policy = node_policies.get(current_target)
                node_mapping = node_index.get(current_target)
                if node_policy is None or node_mapping is None:
                    continue
                actor_features = self._feature_vector(node_mapping, adjacency, compiled, current_target, phase_index)
                critic_features = self._critic_feature_vector(actor_features, compiled)
                actor_hidden, actor_logits_raw = self._forward_actor(behavior_defender_head, actor_features)
                attacker_hidden, attacker_logits_raw = self._forward_actor(behavior_attacker_head, actor_features)
                actor_logits: dict[str, float] = {}
                heuristic_scores: dict[str, float] = {}
                for action_index, action_name in enumerate(action_names):
                    heuristic_scores[action_name] = self._rollout_action_feature_score(
                        node_policy=node_policy,
                        node_mapping=node_mapping,
                        current_target=current_target,
                        action_name=action_name,
                        phase_index=phase_index,
                    )
                    actor_logits[action_name] = round(actor_logits_raw[action_index] + heuristic_scores[action_name], 4)
                probabilities = self._softmax(actor_logits)
                probability_list = [probabilities.get(action_name, 0.0) for action_name in action_names]
                chosen_index = self._sample_action_index(rng, probability_list)
                chosen_action = action_names[chosen_index]
                attacker_logits: dict[str, float] = {}
                attacker_heuristic_scores: dict[str, float] = {}
                for stage_index, stage_name in enumerate(self.attack_stage_names):
                    attacker_heuristic_scores[stage_name] = self._rollout_attack_stage_score(
                        node_policy=node_policy,
                        node_mapping=node_mapping,
                        stage_name=stage_name,
                        phase_index=phase_index,
                    )
                    attacker_logits[stage_name] = round(attacker_logits_raw[stage_index] + attacker_heuristic_scores[stage_name], 4)
                attacker_probabilities = self._softmax(attacker_logits)
                attacker_probability_list = [attacker_probabilities.get(stage_name, 0.0) for stage_name in self.attack_stage_names]
                attacker_target_index = self._sample_action_index(rng, attacker_probability_list)
                chosen_attack_stage = self.attack_stage_names[attacker_target_index]
                reward, attacker_reward, success, attack_success = self._resolve_dual_rollout_outcome(
                    defender_action=chosen_action,
                    attacker_stage=chosen_attack_stage,
                    node_policy=node_policy,
                    node_mapping=node_mapping,
                    phase_index=phase_index,
                )
                critic_hidden, current_value = self._forward_critic(checkpoint, critic_features)
                next_target = ""
                if phase_index + 1 < len(path_sequence):
                    next_step = path_sequence[phase_index + 1]
                    next_target = str(next_step[-1] if next_step else "")
                if next_target and next_target in node_index:
                    next_actor_features = self._feature_vector(node_index[next_target], adjacency, compiled, next_target, phase_index + 1)
                    next_critic_features = self._critic_feature_vector(next_actor_features, compiled)
                    _, next_value = self._forward_critic(checkpoint, next_critic_features)
                else:
                    next_value = 0.0
                td_error = reward + gamma * next_value - current_value
                rollout_buffer.append(
                    {
                        "targetNodeId": current_target,
                        "nodePolicy": node_policy,
                        "nodeMapping": node_mapping,
                        "phaseIndex": phase_index,
                        "actorFeatures": actor_features,
                        "criticFeatures": critic_features,
                        "heuristicScores": [heuristic_scores[action_name] for action_name in action_names],
                        "oldProbabilities": probability_list,
                        "oldLogProb": math.log(max(probability_list[chosen_index], 1e-8)),
                        "chosenIndex": chosen_index,
                        "chosenAction": chosen_action,
                        "attackerHeuristicScores": [attacker_heuristic_scores[stage_name] for stage_name in self.attack_stage_names],
                        "oldAttackProbabilities": attacker_probability_list,
                        "oldAttackLogProb": math.log(max(attacker_probability_list[attacker_target_index], 1e-8)),
                        "attackerTargetIndex": attacker_target_index,
                        "chosenAttackStage": chosen_attack_stage,
                        "reward": reward,
                        "attackerReward": attacker_reward,
                        "success": success,
                        "attackSuccess": attack_success,
                        "value": current_value,
                        "nextValue": next_value,
                        "tdError": td_error,
                        "actorHidden": actor_hidden,
                        "attackerHidden": attacker_hidden,
                        "criticHidden": critic_hidden,
                        "defenderSource": defender_source,
                        "attackerSource": attacker_source,
                    }
                )
                total_reward += reward
                episode_reward += reward
                total_steps += 1
                successful_defenses += 1 if success else 0
                successful_attacks += 1 if attack_success else 0
                episode_trace.append(
                    {
                        "phase": phase_index,
                        "targetNodeId": current_target,
                        "chosenAction": chosen_action,
                        "chosenAttackStage": chosen_attack_stage,
                        "features": actor_features,
                        "reward": reward,
                        "attackerReward": attacker_reward,
                        "success": success,
                        "attackSuccess": attack_success,
                        "oldProbabilities": probabilities,
                        "oldAttackProbabilities": attacker_probabilities,
                        "defenderSource": defender_source,
                        "attackerSource": attacker_source,
                        "tdError": round(td_error, 4),
                        "oldValueEstimate": round(current_value, 4),
                    }
                )
            rewards = [sample["reward"] for sample in rollout_buffer]
            values = [sample["value"] for sample in rollout_buffer]
            next_values = [sample["nextValue"] for sample in rollout_buffer]
            raw_advantages, returns = self._compute_gae(rewards, values, next_values, gamma, gae_lambda)
            normalized_advantages = self._normalize_advantages(raw_advantages)
            attacker_rewards = [sample["attackerReward"] for sample in rollout_buffer]
            attacker_values = [-sample["value"] for sample in rollout_buffer]
            attacker_next_values = [-sample["nextValue"] for sample in rollout_buffer]
            attacker_raw_advantages, attacker_returns = self._compute_gae(attacker_rewards, attacker_values, attacker_next_values, gamma, gae_lambda)
            attacker_normalized_advantages = self._normalize_advantages(attacker_raw_advantages)
            for sample, trace_item, advantage, raw_advantage, target_return, attacker_advantage, attacker_raw_advantage, attacker_return in zip(
                rollout_buffer,
                episode_trace,
                normalized_advantages,
                raw_advantages,
                returns,
                attacker_normalized_advantages,
                attacker_raw_advantages,
                attacker_returns,
            ):
                sample["advantage"] = advantage
                sample["rawAdvantage"] = raw_advantage
                sample["return"] = target_return
                sample["attackerAdvantage"] = attacker_advantage
                sample["rawAttackerAdvantage"] = attacker_raw_advantage
                sample["attackerReturn"] = attacker_return
                sample["stateReturn"] = (target_return - attacker_return) / 2
                trace_item["advantage"] = round(advantage, 4)
                trace_item["rawAdvantage"] = round(raw_advantage, 4)
                trace_item["return"] = round(target_return, 4)
                trace_item["attackerAdvantage"] = round(attacker_advantage, 4)
                trace_item["rawAttackerAdvantage"] = round(attacker_raw_advantage, 4)
                trace_item["attackerReturn"] = round(attacker_return, 4)

            for sample in rollout_buffer:
                trajectory_buffer.append({key: value for key, value in sample.items()})
            if len(trajectory_buffer) > replay_window:
                trajectory_buffer = trajectory_buffer[-replay_window:]
            update_samples = list(trajectory_buffer)
            update_indices = list(range(len(update_samples)))
            policy_loss_total = 0.0
            attacker_policy_loss_total = 0.0
            value_loss_total = 0.0
            entropy_total = 0.0
            clip_count = 0
            attacker_clip_count = 0
            update_count = 0
            step_size = learning_rate * (1.0 + min(1.0, epochs / 1000))

            for _ in range(ppo_epochs):
                rng.shuffle(update_indices)
                for batch_start in range(0, len(update_indices), batch_size):
                    batch_indices = update_indices[batch_start : batch_start + batch_size]
                    defender_actor_gradients = self._init_actor_grads(defender_head)
                    attacker_actor_gradients = self._init_actor_grads(attacker_head)
                    critic_gradients = self._init_critic_grads(checkpoint)
                    for sample_index in batch_indices:
                        sample = update_samples[sample_index]
                        actor_hidden, actor_logits_raw = self._forward_actor(defender_head, sample["actorFeatures"])
                        attacker_hidden, attacker_logits_raw = self._forward_actor(attacker_head, sample["actorFeatures"])
                        logits = [
                            actor_logits_raw[action_index] + float(sample["heuristicScores"][action_index])
                            for action_index in range(len(action_names))
                        ]
                        probabilities_list = self._stable_softmax_list(logits)
                        new_probability = max(probabilities_list[sample["chosenIndex"]], 1e-8)
                        ratio = math.exp(math.log(new_probability) - sample["oldLogProb"])
                        clipped_ratio = self._clip(ratio, 1.0 - clip_epsilon, 1.0 + clip_epsilon)
                        surrogate_unclipped = ratio * sample["advantage"]
                        surrogate_clipped = clipped_ratio * sample["advantage"]
                        if sample["advantage"] >= 0:
                            effective_surrogate = min(surrogate_unclipped, surrogate_clipped)
                        else:
                            effective_surrogate = max(surrogate_unclipped, surrogate_clipped)
                        clipped = ratio != clipped_ratio
                        if clipped:
                            clip_count += 1
                        _, critic_value = self._forward_critic(checkpoint, sample["criticFeatures"])
                        value_error = sample["stateReturn"] - critic_value
                        entropy = -sum(prob * math.log(max(prob, 1e-8)) for prob in probabilities_list)
                        actor_scale = effective_surrogate + entropy_coefficient * entropy
                        self._accumulate_actor_gradients(
                            defender_actor_gradients,
                            defender_head,
                            sample["actorFeatures"],
                            actor_hidden,
                            probabilities_list,
                            sample["chosenIndex"],
                            actor_scale,
                        )
                        attacker_logits = [
                            attacker_logits_raw[stage_index] + float(sample["attackerHeuristicScores"][stage_index])
                            for stage_index in range(len(self.attack_stage_names))
                        ]
                        attacker_probabilities = self._stable_softmax_list(attacker_logits)
                        new_attack_probability = max(attacker_probabilities[sample["attackerTargetIndex"]], 1e-8)
                        attacker_ratio = math.exp(math.log(new_attack_probability) - sample["oldAttackLogProb"])
                        attacker_clipped_ratio = self._clip(attacker_ratio, 1.0 - clip_epsilon, 1.0 + clip_epsilon)
                        attacker_surrogate_unclipped = attacker_ratio * sample["attackerAdvantage"]
                        attacker_surrogate_clipped = attacker_clipped_ratio * sample["attackerAdvantage"]
                        if sample["attackerAdvantage"] >= 0:
                            attacker_effective_surrogate = min(attacker_surrogate_unclipped, attacker_surrogate_clipped)
                        else:
                            attacker_effective_surrogate = max(attacker_surrogate_unclipped, attacker_surrogate_clipped)
                        if attacker_ratio != attacker_clipped_ratio:
                            attacker_clip_count += 1
                        attacker_entropy = -sum(prob * math.log(max(prob, 1e-8)) for prob in attacker_probabilities)
                        attacker_actor_scale = attacker_effective_surrogate + entropy_coefficient * attacker_entropy
                        self._accumulate_actor_gradients(
                            attacker_actor_gradients,
                            attacker_head,
                            sample["actorFeatures"],
                            attacker_hidden,
                            attacker_probabilities,
                            sample["attackerTargetIndex"],
                            attacker_actor_scale,
                        )
                        critic_hidden, _ = self._forward_critic(checkpoint, sample["criticFeatures"])
                        self._accumulate_critic_gradients(
                            critic_gradients,
                            checkpoint,
                            sample["criticFeatures"],
                            critic_hidden,
                            value_coefficient * value_error,
                        )
                        policy_loss_total += -effective_surrogate
                        attacker_policy_loss_total += -attacker_effective_surrogate
                        value_loss_total += 0.5 * (value_error ** 2)
                        entropy_total += entropy + attacker_entropy * 0.5
                        update_count += 1
                    self._apply_actor_gradients(defender_head, defender_actor_gradients, step_size, len(batch_indices))
                    self._apply_actor_gradients(attacker_head, attacker_actor_gradients, step_size * 0.8, len(batch_indices))
                    self._apply_critic_gradients(checkpoint, critic_gradients, critic_step_size, len(batch_indices))

            if (episode_index + 1) % snapshot_interval == 0:
                opponent_pool.append(
                    {
                        "snapshotId": f"snapshot_ep_{episode_index + 1}",
                        "episode": episode_index + 1,
                        "defender": self._copy_head(defender_head),
                        "attacker": self._copy_head(attacker_head),
                        "averageReward": round(episode_reward / max(len(episode_trace), 1), 4),
                        "defenseSuccessRate": round(sum(1 for item in episode_trace if item.get("success")) / max(len(episode_trace), 1), 4),
                        "attackSuccessRate": round(sum(1 for item in episode_trace if item.get("attackSuccess")) / max(len(episode_trace), 1), 4),
                    }
                )
                if len(opponent_pool) > opponent_pool_limit:
                    opponent_pool = opponent_pool[-opponent_pool_limit:]

            node_action_updates: dict[tuple[str, str], float] = {}
            node_update_counts: dict[tuple[str, str], int] = {}
            node_stage_updates: dict[tuple[str, str], float] = {}
            node_stage_counts: dict[tuple[str, str], int] = {}
            for sample in rollout_buffer:
                key = (sample["targetNodeId"], sample["chosenAction"])
                node_action_updates[key] = node_action_updates.get(key, 0.0) + float(sample["rawAdvantage"])
                node_update_counts[key] = node_update_counts.get(key, 0) + 1
                stage_key = (sample["targetNodeId"], sample["chosenAttackStage"])
                node_stage_updates[stage_key] = node_stage_updates.get(stage_key, 0.0) + float(sample["rawAttackerAdvantage"])
                node_stage_counts[stage_key] = node_stage_counts.get(stage_key, 0) + 1
            for (node_id, action_name), aggregated_advantage in node_action_updates.items():
                node_policy = node_policies.get(node_id)
                if node_policy is None:
                    continue
                average_advantage = aggregated_advantage / max(node_update_counts[(node_id, action_name)], 1)
                current_bias = float(node_policy["hostActionBias"].get(action_name, 0.0) or 0.0)
                node_policy["hostActionBias"][action_name] = round(current_bias + learning_rate * 0.5 * average_advantage, 4)
            for (node_id, stage_name), aggregated_advantage in node_stage_updates.items():
                node_policy = node_policies.get(node_id)
                if node_policy is None:
                    continue
                average_advantage = aggregated_advantage / max(node_stage_counts[(node_id, stage_name)], 1)
                current_bias = float(node_policy["attackerStageBias"].get(stage_name, 0.0) or 0.0)
                node_policy["attackerStageBias"][stage_name] = round(current_bias + learning_rate * 0.45 * average_advantage, 4)
            for node_id, node_policy in node_policies.items():
                node_mapping = node_index.get(node_id)
                if node_mapping is None:
                    continue
                actor_features = self._feature_vector(node_mapping, adjacency, compiled, node_id, 0)
                critic_features = self._critic_feature_vector(actor_features, compiled)
                _, updated_value = self._forward_critic(checkpoint, critic_features)
                node_policy["valueEstimate"] = round(updated_value, 4)

            training_trace.append(
                {
                    "episode": episode_index + 1,
                    "reward": round(episode_reward, 4),
                    "steps": len(episode_trace),
                    "batchSize": batch_size,
                    "replayBufferSize": len(update_samples),
                    "ppoEpochs": ppo_epochs,
                    "clipEpsilon": clip_epsilon,
                    "defenderSource": defender_source,
                    "attackerSource": attacker_source,
                    "policyLoss": round(policy_loss_total / max(update_count, 1), 4),
                    "attackerPolicyLoss": round(attacker_policy_loss_total / max(update_count, 1), 4),
                    "valueLoss": round(value_loss_total / max(update_count, 1), 4),
                    "entropy": round(entropy_total / max(update_count, 1), 4),
                    "clipFraction": round(clip_count / max(update_count, 1), 4),
                    "attackerClipFraction": round(attacker_clip_count / max(update_count, 1), 4),
                    "trace": episode_trace,
                }
            )

        rollout_summary["nodePolicies"] = node_policies
        rollout_summary["trainingTrace"] = training_trace
        rollout_summary["averageEpisodeReward"] = round(total_reward / max(episodes, 1), 4)
        rollout_summary["defenseSuccessRate"] = round(successful_defenses / max(total_steps, 1), 4)
        rollout_summary["attackSuccessRate"] = round(successful_attacks / max(total_steps, 1), 4)
        rollout_summary["checkpoint"] = checkpoint
        population_snapshots, evaluation_matrix = self._build_population_evaluation_matrix(
            compiled=compiled,
            node_index=node_index,
            adjacency=adjacency,
            node_policies=node_policies,
            attack_paths=attack_paths,
            checkpoint=checkpoint,
            snapshots=opponent_pool,
            defender_head=defender_head,
            attacker_head=attacker_head,
        )
        rollout_summary["selfPlay"] = {
            "snapshotInterval": snapshot_interval,
            "opponentPoolSize": len(opponent_pool),
            "opponentPoolLimit": opponent_pool_limit,
            "trajectoryBufferSize": len(trajectory_buffer),
            "replayWindow": replay_window,
            "poolEpisodes": [snapshot.get("episode") for snapshot in opponent_pool],
            "populationSnapshots": population_snapshots,
            "evaluationMatrix": evaluation_matrix,
        }
        rollout_summary["optimizer"] = {
            "objective": "mappo_symmetric_shared_critic_ppo",
            "clipEpsilon": clip_epsilon,
            "gaeLambda": gae_lambda,
            "gamma": gamma,
            "entropyCoefficient": entropy_coefficient,
            "valueCoefficient": value_coefficient,
            "ppoEpochs": ppo_epochs,
            "batchSize": batch_size,
            "actorHeads": ["defender", "attacker"],
            "criticMode": "centralized",
            "trainingRegime": "symmetric_self_play",
            "opponentSampling": "snapshot_pool",
        }
        return rollout_summary

    def _build_policy_artifact(self, scenario: Scenario | None, epochs: int, learning_rate: float, runtime_config: dict) -> dict:
        compiled = self._compiled_topology(scenario)
        node_mappings = [item for item in compiled.get("nodeMappings", []) if isinstance(item, dict)]
        host_connectivity = [item for item in compiled.get("hostConnectivity", []) if isinstance(item, dict)]
        service_exposure = [item for item in compiled.get("serviceExposure", []) if isinstance(item, dict)]

        topology_bias = {
            "coreNodeRatio": round(
                sum(1 for item in node_mappings if str(item.get("sourceZone", "")).lower() == "core") / max(len(node_mappings), 1),
                4,
            ),
            "operationalNodeRatio": round(
                sum(1 for item in node_mappings if str(item.get("sourceZone", "")).lower() == "operational") / max(len(node_mappings), 1),
                4,
            ),
            "edgeDensity": round(len(host_connectivity) / max(len(node_mappings), 1), 4),
            "industrialServiceRatio": round(
                sum(1 for item in service_exposure if "OTService" in list(item.get("services", []))) / max(len(service_exposure), 1),
                4,
            ),
        }

        training_factor = min(1.0, max(0.15, epochs / 1200))
        rollout_summary = self._train_rollout_policy(scenario, epochs, learning_rate)
        return {
            "type": "mappo_symmetric_shared_critic_actor_critic",
            "version": "v8-mappo-symmetric-selfplay",
            "trainedEpochs": epochs,
            "learningRate": learning_rate,
            "topologyBias": topology_bias,
            "rolloutSummary": rollout_summary,
            "hostActionWeights": {
                "Analyse": {
                    "base": 0.32,
                    "suspicious_host": 0.8,
                    "high_value_target": 0.45,
                    "not_analysed": 0.36,
                    "value_estimate": 0.18,
                    "training_factor": 0.18,
                },
                "Misinform": {
                    "base": 0.28,
                    "high_value_target": 0.5,
                    "already_hardened_penalty": -0.42,
                    "industrial_service_bonus": 0.4,
                    "value_estimate": 0.22,
                    "training_factor": 0.22,
                },
                "Remove": {
                    "base": 0.18,
                    "suspicious_host": 1.1,
                    "recent_attack_bonus": 0.55,
                    "value_estimate": 0.26,
                    "training_factor": 0.24,
                },
                "DecoyApache": {
                    "base": 0.2,
                    "high_value_target": 0.42,
                    "edge_exposure_bonus": 0.36,
                    "value_estimate": 0.16,
                    "training_factor": 0.14,
                },
                "Restore": {
                    "base": 0.12,
                    "recent_attack_bonus": 0.7,
                    "round_late_bonus": 0.22,
                    "value_estimate": 0.2,
                    "training_factor": 0.12,
                },
                "Sleep": {
                    "base": 0.05,
                },
            },
            "networkActionWeights": {
                "BlockTraffic": {
                    "base": 0.3,
                    "suspicious_ip": 0.9,
                    "training_factor": 0.2,
                },
                "RetakeControl": {
                    "base": 0.22,
                    "suspicious_ip": 0.8,
                    "training_factor": 0.18,
                },
                "RemoveOtherSessions": {
                    "base": 0.24,
                    "round_late_bonus": 0.18,
                    "training_factor": 0.16,
                },
                "AllowTraffic": {
                    "base": 0.08,
                },
                "Sleep": {
                    "base": 0.04,
                },
            },
            "scalers": {
                "trainingFactor": round(training_factor, 4),
                "topologyExposureFactor": round(min(1.0, topology_bias["edgeDensity"] / 2), 4),
                "industrialFactor": round(topology_bias["industrialServiceRatio"], 4),
            },
            "runtimeConfig": runtime_config,
        }

    def _normalize_runtime_config(self, runtime_config: dict | None) -> dict:
        config = dict(runtime_config or {})
        config.setdefault("algorithm", self.supported_algorithm if config.get("algorithm") is None else config["algorithm"])
        return config

    def _is_mappo_model(self, model: StrategyModel | None = None, payload_runtime_config: dict | None = None, name: str | None = None) -> bool:
        runtime_config = payload_runtime_config or ({} if model is None else model.runtime_config)
        algorithm = str(runtime_config.get("algorithm", "")).upper()
        candidate_name = name or ("" if model is None else model.name)
        return algorithm == self.supported_algorithm or "MAPPO" in candidate_name.upper()

    def _artifact_path_for_model(self, model: StrategyModel) -> Path:
        artifacts_dir = Path(settings.model_artifacts_dir)
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        return artifacts_dir / f"{model.id}.json"

    def list(self, db: Session) -> list[StrategyModel]:
        return db.query(StrategyModel).order_by(StrategyModel.updated_at.desc()).all()

    def get(self, db: Session, model_id: str) -> StrategyModel | None:
        return db.get(StrategyModel, model_id)

    def get_active(self, db: Session) -> StrategyModel | None:
        return db.query(StrategyModel).filter(StrategyModel.status == "active").order_by(StrategyModel.updated_at.desc()).first()

    def get_preferred_for_scenario(self, db: Session, scenario_id: str) -> StrategyModel | None:
        active_for_scenario = (
            db.query(StrategyModel)
            .filter(StrategyModel.status == "active", StrategyModel.scenario_id == scenario_id)
            .order_by(StrategyModel.updated_at.desc())
            .first()
        )
        if active_for_scenario is not None:
            return active_for_scenario

        ready_for_scenario = (
            db.query(StrategyModel)
            .filter(StrategyModel.status.in_(["ready", "active"]), StrategyModel.scenario_id == scenario_id)
            .order_by(StrategyModel.updated_at.desc())
            .first()
        )
        if ready_for_scenario is not None:
            return ready_for_scenario

        return self.get_active(db)

    def get_overview(self, db: Session) -> dict:
        models = self.list(db)
        active_model = self.get_active(db)
        return {
            "activeModelId": None if active_model is None else active_model.id,
            "counts": {
                "total": len(models),
                "active": sum(1 for model in models if model.status == "active"),
                "ready": sum(1 for model in models if model.status == "ready"),
                "untrained": sum(1 for model in models if model.status == "untrained"),
            },
            "models": models,
        }

    def create(self, db: Session, payload: StrategyModelCreate) -> StrategyModel:
        scene = ""
        if payload.scenario_id:
            scenario = db.get(Scenario, payload.scenario_id)
            scene = scenario.name if scenario else ""
        runtime_config = self._normalize_runtime_config(payload.runtime_config)
        status = "untrained" if self._is_mappo_model(payload_runtime_config=runtime_config, name=payload.name) else "placeholder"
        model = StrategyModel(
            name=payload.name,
            version=payload.version,
            status=status,
            scenario_id=payload.scenario_id,
            scene=scene,
            notes=payload.notes,
            runtime_config=runtime_config,
        )
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    def train(self, db: Session, model: StrategyModel, payload: StrategyModelTrainRequest) -> StrategyModel:
        if not self._is_mappo_model(model=model, payload_runtime_config=payload.runtime_config):
            raise ValueError("Only MAPPO策略模型 is implemented on the backend. Other models remain frontend placeholders.")
        scenario = db.get(Scenario, payload.scenario_id)
        runtime_config = self._build_mappo_runtime_profile(payload.epochs, self._normalize_runtime_config(payload.runtime_config))
        artifact_path = self._artifact_path_for_model(model)
        artifact_content = {
            "modelId": model.id,
            "name": model.name,
            "version": model.version,
            "algorithm": self.supported_algorithm,
            "scenarioId": payload.scenario_id,
            "scenarioName": "" if scenario is None else scenario.name,
            "epochs": payload.epochs,
            "learningRate": payload.learning_rate,
            "trainedAt": datetime.now(timezone.utc).isoformat(),
            "runtimeConfig": runtime_config,
            "policyModel": self._build_policy_artifact(scenario, payload.epochs, payload.learning_rate, runtime_config),
        }
        artifact_path.write_text(json.dumps(artifact_content, ensure_ascii=False, indent=2), encoding="utf-8")
        rollout_summary = artifact_content["policyModel"]["rolloutSummary"]

        model.status = "ready"
        model.scenario_id = payload.scenario_id
        model.scene = scenario.name if scenario else ""
        model.notes = payload.notes
        model.runtime_config = runtime_config
        model.artifact_path = str(artifact_path)
        model.metrics = {
            "algorithm": self.supported_algorithm,
            "winRate": round(float(rollout_summary.get("defenseSuccessRate", runtime_config["defenseStrength"])) * 100),
            "avgReward": round(float(rollout_summary.get("averageEpisodeReward", 0.35 + runtime_config["deceptionDefenseBias"] * 0.45)), 2),
            "attackSuccessRate": round(float(rollout_summary.get("attackSuccessRate", 0.0)) * 100, 2),
            "epochs": payload.epochs,
            "learningRate": payload.learning_rate,
            "defenseStrength": runtime_config["defenseStrength"],
            "deceptionDefenseBias": runtime_config["deceptionDefenseBias"],
            "beliefSuppression": runtime_config["beliefSuppression"],
            "policyType": artifact_content["policyModel"]["type"],
            "policyVersion": artifact_content["policyModel"]["version"],
        }
        model.last_trained_at = datetime.now(timezone.utc)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    def activate(self, db: Session, model: StrategyModel) -> StrategyModel:
        if not self._is_mappo_model(model=model):
            raise ValueError("Only MAPPO策略模型 can be activated for real backend execution.")
        if model.status not in {"ready", "active"}:
            raise ValueError("The selected MAPPO策略模型 must be trained before activation.")
        active_models = db.query(StrategyModel).filter(StrategyModel.status == "active").all()
        for active_model in active_models:
            if active_model.id != model.id:
                active_model.status = "ready"
                db.add(active_model)
        model.status = "active"
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    def delete(self, db: Session, model: StrategyModel) -> None:
        db.delete(model)
        db.commit()
