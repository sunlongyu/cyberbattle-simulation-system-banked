from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from uuid import uuid4

from sqlalchemy.orm import Session

from app.adapters.cyborg import CyborgAdapter, create_cyborg_adapter
from app.core.config import settings
from app.models.scenario import Scenario
from app.models.simulation import AnalysisResult, SimulationEvent, SimulationSession
from app.models.strategy_model import StrategyModel


class SimulationService:
    def __init__(self, adapter: CyborgAdapter | None = None) -> None:
        self.adapter = adapter or create_cyborg_adapter(settings.simulation_backend)

    def _initialize_runtime_metrics(self, runtime_state: dict) -> dict:
        initialized = {
            **runtime_state,
            "beliefHistory": list(runtime_state.get("beliefHistory", [])),
            "rewardHistory": list(runtime_state.get("rewardHistory", [])),
            "strategyHistory": list(runtime_state.get("strategyHistory", [])),
            "eventHistory": list(runtime_state.get("eventHistory", [])),
            "successHistory": list(runtime_state.get("successHistory", [])),
        }
        initialized["topologyNodeStates"] = self._node_states_from_runtime(initialized)
        return initialized

    def _compiled_topology(self, runtime_state: dict) -> dict:
        scenario = runtime_state.get("scenario", {})
        parameters = scenario.get("parameters", {}) if isinstance(scenario, dict) else {}
        compiled = parameters.get("compiledTopology", {}) if isinstance(parameters, dict) else {}
        return compiled if isinstance(compiled, dict) else {}

    def _compiled_host_index(self, runtime_state: dict) -> dict[str, dict]:
        host_index: dict[str, dict] = {}
        for mapping in self._compiled_topology(runtime_state).get("nodeMappings", []):
            if not isinstance(mapping, dict):
                continue
            hostname = str(mapping.get("compiledHostname", "")).strip()
            if not hostname:
                continue
            host_index[hostname.lower()] = mapping
        return host_index

    def _node_ref_from_mapping(
        self,
        mapping: dict,
        fallback_hostname: str = "",
        inferred_from: str = "explicit_hostname",
        confidence: float = 1.0,
    ) -> dict:
        source_node_id = str(mapping.get("sourceNodeId", ""))
        return {
            "sourceNodeId": source_node_id,
            "sourceLabel": str(mapping.get("sourceLabel", source_node_id)),
            "compiledHostname": str(mapping.get("compiledHostname", fallback_hostname)),
            "compiledSubnet": str(mapping.get("compiledSubnet", "")),
            "sourceZone": str(mapping.get("sourceZone", "")),
            "sourceType": str(mapping.get("sourceType", "")),
            "inferredFrom": inferred_from,
            "confidence": round(max(0.0, min(confidence, 1.0)), 4),
        }

    def _extract_node_refs(self, value: object, host_index: dict[str, dict]) -> list[dict]:
        if not host_index:
            return []
        text = str(value or "")
        matches: list[dict] = []
        seen: set[str] = set()
        for hostname, mapping in host_index.items():
            if not re.search(rf"\b{re.escape(hostname)}\b", text, flags=re.IGNORECASE):
                continue
            source_node_id = str(mapping.get("sourceNodeId", ""))
            if source_node_id in seen:
                continue
            seen.add(source_node_id)
            matches.append(
                self._node_ref_from_mapping(
                    mapping,
                    fallback_hostname=hostname,
                    inferred_from="explicit_hostname",
                    confidence=1.0,
                )
            )
        return matches

    def _attacker_entry_node_id(self, runtime_state: dict) -> str:
        scenario = runtime_state.get("scenario", {})
        attacker_config = scenario.get("attackerConfig", {}) if isinstance(scenario, dict) else {}
        if not isinstance(attacker_config, dict):
            return ""
        return str(attacker_config.get("entryNodeId") or attacker_config.get("sourceNodeId") or "").strip()

    def _infer_attacker_targets(self, runtime_state: dict, attacker_action: object) -> list[dict]:
        host_index = self._compiled_host_index(runtime_state)
        explicit = self._extract_node_refs(attacker_action, host_index)
        if explicit:
            return explicit

        compiled_topology = self._compiled_topology(runtime_state)
        connectivity = [item for item in compiled_topology.get("hostConnectivity", []) if isinstance(item, dict)]
        if not connectivity:
            return []

        entry_node_id = self._attacker_entry_node_id(runtime_state)
        previous_targets: list[tuple[str, float]] = []
        for item in reversed(list(runtime_state.get("strategyHistory", []))):
            for target in item.get("attackerTargets", []):
                source_node_id = str(target.get("sourceNodeId", ""))
                if source_node_id:
                    previous_targets.append((source_node_id, float(target.get("confidence", 0.7) or 0.7)))
            if previous_targets:
                break

        candidate_sources = previous_targets or ([(entry_node_id, 0.65)] if entry_node_id else [])
        if not candidate_sources:
            return []

        candidates: list[tuple[str, str, float]] = []
        for source_node_id, inherited_confidence in candidate_sources:
            for edge in connectivity:
                if str(edge.get("sourceNodeId", "")) != source_node_id:
                    continue
                target_node_id = str(edge.get("targetNodeId", ""))
                if not target_node_id:
                    continue
                inference_source = "history_propagation" if previous_targets else "entry_connectivity"
                confidence = min(0.92, inherited_confidence if previous_targets else 0.72)
                if all(existing[0] != target_node_id for existing in candidates):
                    candidates.append((target_node_id, inference_source, confidence))

        if not candidates and entry_node_id:
            candidates = [(entry_node_id, "entry_connectivity", 0.58)]

        ranked_targets: list[tuple[int, float, str, dict]] = []
        action_text = str(attacker_action or "").lower()
        attack_keywords = ("exploit", "privilege", "lateral", "impact", "service", "remote", "discover")
        for candidate, inference_source, confidence in candidates:
            mapping = next(
                (
                    item
                    for item in compiled_topology.get("nodeMappings", [])
                    if isinstance(item, dict) and str(item.get("sourceNodeId", "")) == candidate
                ),
                None,
            )
            if mapping is None:
                continue
            score = 0
            zone = str(mapping.get("sourceZone", "")).lower()
            node_type = str(mapping.get("sourceType", "")).lower()
            if zone in {"core", "operational"}:
                score += 2
            if node_type in {"control-center", "scada", "rtu", "plc", "ics"}:
                score += 2
            if any(keyword in action_text for keyword in attack_keywords):
                score += 1
            ranked_targets.append((score, confidence, inference_source, mapping))

        ranked_targets.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [
            self._node_ref_from_mapping(
                item[3],
                inferred_from=item[2],
                confidence=item[1],
            )
            for item in ranked_targets[:2]
        ]

    def _map_observation_hosts(self, observation: object, host_index: dict[str, dict]) -> list[dict]:
        if not isinstance(observation, dict):
            return []
        mapped_hosts: list[dict] = []
        seen: set[str] = set()
        for host_name, host_value in observation.items():
            if str(host_name).lower() == "success":
                continue
            mapping = host_index.get(str(host_name).lower())
            if mapping is None:
                continue
            source_node_id = str(mapping.get("sourceNodeId", ""))
            if source_node_id in seen:
                continue
            seen.add(source_node_id)
            host_details = host_value if isinstance(host_value, dict) else {}
            mapped_hosts.append(
                {
                    "sourceNodeId": source_node_id,
                    "sourceLabel": str(mapping.get("sourceLabel", source_node_id)),
                    "compiledHostname": str(mapping.get("compiledHostname", host_name)),
                    "compiledSubnet": str(mapping.get("compiledSubnet", "")),
                    "activityKeys": sorted(str(key) for key in host_details.keys()),
                }
            )
        return mapped_hosts

    def _build_topology_context(
        self,
        runtime_state: dict,
        attacker_action: object,
        defender_action: object,
        events: list[dict],
        observation: object,
    ) -> dict:
        host_index = self._compiled_host_index(runtime_state)
        compiled_topology = self._compiled_topology(runtime_state)
        attacker_targets = self._infer_attacker_targets(runtime_state, attacker_action)
        defender_targets = self._extract_node_refs(defender_action, host_index)
        event_targets: list[dict] = []
        for event in events:
            event_targets.extend(self._extract_node_refs(event.get("message", ""), host_index))
        deduped_events: list[dict] = []
        seen_event_nodes: set[str] = set()
        for item in event_targets:
            source_node_id = str(item.get("sourceNodeId", ""))
            if source_node_id in seen_event_nodes:
                continue
            seen_event_nodes.add(source_node_id)
            deduped_events.append(item)

        return {
            "compiledScenarioPath": compiled_topology.get("compiledScenarioPath"),
            "nodeMappings": list(compiled_topology.get("nodeMappings", [])),
            "linkMappings": list(compiled_topology.get("linkMappings", [])),
            "hostConnectivity": list(compiled_topology.get("hostConnectivity", [])),
            "serviceExposure": list(compiled_topology.get("serviceExposure", [])),
            "subnetMappings": list(compiled_topology.get("subnetMappings", [])),
            "attackerTargets": attacker_targets,
            "defenderTargets": defender_targets,
            "eventTargets": deduped_events,
            "observationNodes": self._map_observation_hosts(observation, host_index),
        }

    def _empty_node_state(self, mapping: dict) -> dict:
        source_node_id = str(mapping.get("sourceNodeId", ""))
        return {
            "sourceNodeId": source_node_id,
            "sourceLabel": str(mapping.get("sourceLabel", source_node_id)),
            "compiledHostname": str(mapping.get("compiledHostname", "")),
            "compiledSubnet": str(mapping.get("compiledSubnet", "")),
            "sourceZone": str(mapping.get("sourceZone", "")),
            "sourceType": str(mapping.get("sourceType", "")),
            "currentStatus": "idle",
            "latestRound": 0,
            "latestAttackerAction": None,
            "latestDefenderAction": None,
            "lastEvent": None,
            "observationActivityKeys": [],
            "neighborNodeIds": [],
            "exposedServices": [],
            "riskScore": 0.0,
            "confidence": 0.0,
            "inferredFrom": "none",
            "timeline": [],
            "flags": {
                "observed": False,
                "attacked": False,
                "analyzed": False,
                "misinformed": False,
                "removed": False,
                "decoyed": False,
                "restored": False,
            },
        }

    def _append_timeline(self, node_state: dict, round_index: int, category: str, detail: str) -> None:
        timeline = node_state.setdefault("timeline", [])
        timeline.append(
            {
                "round": round_index,
                "category": category,
                "detail": detail,
            }
        )

    def _finalize_node_state(self, node_state: dict) -> dict:
        timeline = sorted(node_state.get("timeline", []), key=lambda item: (int(item.get("round", 0) or 0), item.get("category", "")))
        node_state["timeline"] = timeline
        flags = node_state.get("flags", {})
        risk_score = 0.0
        if flags.get("attacked"):
            risk_score += 0.45
        if flags.get("observed"):
            risk_score += 0.15
        if node_state.get("sourceZone") in {"core", "operational"}:
            risk_score += 0.1
        if flags.get("analyzed"):
            risk_score -= 0.08
        if flags.get("misinformed"):
            risk_score -= 0.12
        if flags.get("decoyed"):
            risk_score -= 0.1
        if flags.get("removed"):
            risk_score -= 0.2
        if flags.get("restored"):
            risk_score -= 0.15
        node_state["riskScore"] = round(max(0.0, min(risk_score, 1.0)), 4)
        return node_state

    def _node_states_from_runtime(self, runtime_state: dict) -> list[dict]:
        compiled_topology = self._compiled_topology(runtime_state)
        node_states: dict[str, dict] = {}
        for mapping in compiled_topology.get("nodeMappings", []):
            if not isinstance(mapping, dict):
                continue
            source_node_id = str(mapping.get("sourceNodeId", ""))
            if not source_node_id:
                continue
            node_states[source_node_id] = self._empty_node_state(mapping)

        for edge in compiled_topology.get("hostConnectivity", []):
            if not isinstance(edge, dict):
                continue
            source_node_id = str(edge.get("sourceNodeId", ""))
            target_node_id = str(edge.get("targetNodeId", ""))
            node_state = node_states.get(source_node_id)
            if node_state is None or not target_node_id:
                continue
            if target_node_id not in node_state["neighborNodeIds"]:
                node_state["neighborNodeIds"].append(target_node_id)

        for exposure in compiled_topology.get("serviceExposure", []):
            if not isinstance(exposure, dict):
                continue
            node_id = str(exposure.get("nodeId", ""))
            node_state = node_states.get(node_id)
            if node_state is None:
                continue
            for service in exposure.get("services", []):
                service_name = str(service)
                if service_name not in node_state["exposedServices"]:
                    node_state["exposedServices"].append(service_name)

        for entry in runtime_state.get("rewardHistory", []):
            round_index = int(entry.get("round", 0) or 0)
            for observed in entry.get("observationNodes", []):
                source_node_id = str(observed.get("sourceNodeId", ""))
                node_state = node_states.get(source_node_id)
                if node_state is None:
                    continue
                node_state["flags"]["observed"] = True
                node_state["latestRound"] = max(node_state["latestRound"], round_index)
                node_state["observationActivityKeys"] = list(observed.get("activityKeys", []))
                self._append_timeline(
                    node_state,
                    round_index,
                    "observation",
                    f"observed activity keys: {', '.join(observed.get('activityKeys', [])) or 'none'}",
                )
                if node_state["currentStatus"] == "idle":
                    node_state["currentStatus"] = "observed"

        for entry in runtime_state.get("strategyHistory", []):
            round_index = int(entry.get("round", 0) or 0)
            attacker_action = entry.get("attackerAction")
            defender_action = entry.get("defenderAction")

            for target in entry.get("attackerTargets", []):
                source_node_id = str(target.get("sourceNodeId", ""))
                node_state = node_states.get(source_node_id)
                if node_state is None:
                    continue
                node_state["flags"]["attacked"] = True
                node_state["latestAttackerAction"] = attacker_action
                node_state["confidence"] = max(float(node_state.get("confidence", 0.0)), float(target.get("confidence", 0.0) or 0.0))
                node_state["inferredFrom"] = str(target.get("inferredFrom", "unknown"))
                node_state["latestRound"] = max(node_state["latestRound"], round_index)
                node_state["currentStatus"] = "under_attack"
                self._append_timeline(node_state, round_index, "attacker", str(attacker_action))

            defender_action_text = str(defender_action or "").lower()
            for target in entry.get("defenderTargets", []):
                source_node_id = str(target.get("sourceNodeId", ""))
                node_state = node_states.get(source_node_id)
                if node_state is None:
                    continue
                node_state["latestDefenderAction"] = defender_action
                node_state["latestRound"] = max(node_state["latestRound"], round_index)
                if "analyse" in defender_action_text:
                    node_state["flags"]["analyzed"] = True
                    node_state["currentStatus"] = "analyzed"
                elif "misinform" in defender_action_text:
                    node_state["flags"]["misinformed"] = True
                    node_state["currentStatus"] = "deceived"
                elif "remove" in defender_action_text:
                    node_state["flags"]["removed"] = True
                    node_state["currentStatus"] = "contained"
                elif "decoy" in defender_action_text:
                    node_state["flags"]["decoyed"] = True
                    node_state["currentStatus"] = "decoyed"
                elif "restore" in defender_action_text:
                    node_state["flags"]["restored"] = True
                    node_state["currentStatus"] = "restored"
                elif node_state["currentStatus"] == "idle":
                    node_state["currentStatus"] = "defended"
                self._append_timeline(node_state, round_index, "defender", str(defender_action))

        for entry in runtime_state.get("eventHistory", []):
            round_index = int(entry.get("round", 0) or 0)
            for target in entry.get("targets", []):
                source_node_id = str(target.get("sourceNodeId", ""))
                node_state = node_states.get(source_node_id)
                if node_state is None:
                    continue
                node_state["lastEvent"] = entry.get("message")
                node_state["latestRound"] = max(node_state["latestRound"], round_index)
                self._append_timeline(node_state, round_index, "event", str(entry.get("message", "")))

        return [self._finalize_node_state(item) for item in node_states.values()]

    def _record_step_metrics(self, runtime_state: dict, step_result) -> dict:
        belief_history = list(runtime_state.get("beliefHistory", []))
        reward_history = list(runtime_state.get("rewardHistory", []))
        strategy_history = list(runtime_state.get("strategyHistory", []))
        event_history = list(runtime_state.get("eventHistory", []))
        success_history = list(runtime_state.get("successHistory", []))
        topology_context = self._build_topology_context(
            runtime_state=runtime_state,
            attacker_action=step_result.attacker_action,
            defender_action=step_result.defender_action,
            events=step_result.events,
            observation=runtime_state.get("lastObservation"),
        )

        belief_history.append(
            {
                "round": runtime_state["round"],
                "value": step_result.attacker_belief,
            }
        )
        reward_history.append(
            {
                "round": runtime_state["round"],
                "attacker": step_result.payoff.get("attacker", 0.0),
                "defender": step_result.payoff.get("defender", 0.0),
                "cumulative": runtime_state.get("cumulative_payoff", {}),
                "raw": (getattr(step_result, "metadata", {}) or {}).get("rawPayoff", {}),
                "successState": (getattr(step_result, "metadata", {}) or {}).get("successState"),
                "observationNodes": topology_context["observationNodes"],
            }
        )
        strategy_history.append(
            {
                "round": runtime_state["round"],
                "attackerAction": step_result.attacker_action,
                "defenderAction": step_result.defender_action,
                "attackerTargets": topology_context["attackerTargets"],
                "defenderTargets": topology_context["defenderTargets"],
            }
        )
        event_history.extend(
            [
                {
                    "round": runtime_state["round"],
                    "actor": event["actor"],
                    "level": event["level"],
                    "message": event["message"],
                    "targets": self._extract_node_refs(event["message"], self._compiled_host_index(runtime_state)),
                }
                for event in step_result.events
            ]
        )
        if self._infer_attack_attempted(step_result):
            success_history.append(
                {
                    "round": runtime_state["round"],
                    "success": self._infer_attack_success(step_result),
                }
            )

        runtime_state["beliefHistory"] = belief_history
        runtime_state["rewardHistory"] = reward_history
        runtime_state["strategyHistory"] = strategy_history
        runtime_state["eventHistory"] = event_history
        runtime_state["successHistory"] = success_history
        runtime_state["topologyContext"] = topology_context
        runtime_state["topologyNodeStates"] = self._node_states_from_runtime(runtime_state)
        return runtime_state

    def _infer_attack_attempted(self, step_result) -> bool:
        explicit = getattr(step_result, "attack_attempted", None)
        if explicit is not None:
            return bool(explicit)
        phase = str(getattr(step_result, "phase", "")).lower()
        return phase in {"attack", "impact", "exploit"}

    def _infer_attack_success(self, step_result) -> bool:
        explicit = getattr(step_result, "attack_success", None)
        if explicit is not None:
            return bool(explicit)
        attacker_reward = float(step_result.payoff.get("attacker", 0.0))
        defender_reward = float(step_result.payoff.get("defender", 0.0))
        signal = str(step_result.signal).lower()
        phase = str(getattr(step_result, "phase", "")).lower()
        if any(keyword in signal for keyword in ("blocked", "deceived", "isolated", "未被突破", "命中诱捕", "下降")):
            return False
        if phase not in {"attack", "impact", "exploit"}:
            return False
        if any(keyword in signal for keyword in ("success", "impact", "breach", "突破", "穿透")):
            return True
        return attacker_reward > defender_reward and attacker_reward > 0

    def _build_result_metrics(self, session: SimulationSession) -> dict:
        runtime_state = session.runtime_state or {}
        success_history = list(runtime_state.get("successHistory", []))
        success_total = len(success_history)
        success_count = sum(1 for item in success_history if item.get("success"))
        success_rate = round(success_count / success_total, 4) if success_total else 0.0

        attacker_actions: dict[str, int] = {}
        defender_actions: dict[str, int] = {}
        for item in runtime_state.get("strategyHistory", []):
            attacker_action = str(item.get("attackerAction", "unknown"))
            defender_action = str(item.get("defenderAction", "unknown"))
            attacker_actions[attacker_action] = attacker_actions.get(attacker_action, 0) + 1
            defender_actions[defender_action] = defender_actions.get(defender_action, 0) + 1

        topology_context = runtime_state.get("topologyContext", {})
        topology_trace = [
            {
                "round": item.get("round"),
                "attackerAction": item.get("attackerAction"),
                "defenderAction": item.get("defenderAction"),
                "attackerTargets": item.get("attackerTargets", []),
                "defenderTargets": item.get("defenderTargets", []),
            }
            for item in runtime_state.get("strategyHistory", [])
        ]

        return {
            "beliefCurve": list(runtime_state.get("beliefHistory", [])),
            "rewardCurve": list(runtime_state.get("rewardHistory", [])),
            "cumulativeRewards": runtime_state.get("cumulative_payoff", {}),
            "strategyDistribution": {
                "attacker": attacker_actions,
                "defender": defender_actions,
            },
            "attackSuccessRate": {
                "total": success_total,
                "success": success_count,
                "rate": success_rate,
            },
            "eventCount": len(runtime_state.get("eventHistory", [])),
            "compiledTopology": {
                "nodeMappings": list(topology_context.get("nodeMappings", [])),
                "linkMappings": list(topology_context.get("linkMappings", [])),
                "hostConnectivity": list(topology_context.get("hostConnectivity", [])),
                "serviceExposure": list(topology_context.get("serviceExposure", [])),
                "subnetMappings": list(topology_context.get("subnetMappings", [])),
            },
            "topologyActionTrace": topology_trace,
            "topologyEventTrace": list(runtime_state.get("eventHistory", [])),
            "topologyNodeStates": list(runtime_state.get("topologyNodeStates", [])),
        }

    def _report_path_for_session(self, session: SimulationSession) -> Path:
        reports_dir = Path(settings.reports_dir)
        reports_dir.mkdir(parents=True, exist_ok=True)
        return reports_dir / f"{session.id}.md"

    def _render_report_markdown(self, session: SimulationSession, metrics: dict) -> str:
        scenario_name = session.runtime_state.get("scenario", {}).get("name", session.scenario_id)
        model_name = session.runtime_state.get("model", {}).get("name", "none")
        model_version = session.runtime_state.get("model", {}).get("version", "")
        cumulative = metrics.get("cumulativeRewards", {})
        success = metrics.get("attackSuccessRate", {})
        attacker_distribution = metrics.get("strategyDistribution", {}).get("attacker", {})
        defender_distribution = metrics.get("strategyDistribution", {}).get("defender", {})

        def _format_distribution(title: str, distribution: dict) -> str:
            if not distribution:
                return f"### {title}\n\n- no actions recorded"
            rows = "\n".join(f"- `{action}`: {count}" for action, count in sorted(distribution.items()))
            return f"### {title}\n\n{rows}"

        return (
            f"# Simulation Report\n\n"
            f"- Scenario: `{scenario_name}`\n"
            f"- Model: `{model_name}`\n"
            f"- Model Version: `{model_version}`\n"
            f"- Simulation ID: `{session.id}`\n"
            f"- Current Round: `{session.current_round}`\n"
            f"- Phase: `{session.phase}`\n"
            f"- Completed At: `{datetime.now(timezone.utc).isoformat()}`\n\n"
            f"## Summary Metrics\n\n"
            f"- Attacker cumulative reward: `{cumulative.get('attacker', 0.0)}`\n"
            f"- Defender cumulative reward: `{cumulative.get('defender', 0.0)}`\n"
            f"- Defender reward advantage: `{round(cumulative.get('defender', 0.0) - cumulative.get('attacker', 0.0), 4)}`\n"
            f"- Attack success count: `{success.get('success', 0)}` / `{success.get('total', 0)}`\n"
            f"- Attack success rate: `{success.get('rate', 0.0)}`\n"
            f"- Recorded events: `{metrics.get('eventCount', 0)}`\n\n"
            f"## Belief History\n\n"
            f"{metrics.get('beliefCurve', [])}\n\n"
            f"## Reward History\n\n"
            f"{metrics.get('rewardCurve', [])}\n\n"
            f"{_format_distribution('Attacker Action Distribution', attacker_distribution)}\n\n"
            f"{_format_distribution('Defender Action Distribution', defender_distribution)}\n"
        )

    def get_result(self, db: Session, result_id: str) -> AnalysisResult | None:
        return db.get(AnalysisResult, result_id)

    def get_latest_session_for_result(self, db: Session, result: AnalysisResult) -> SimulationSession | None:
        if result.simulation_session_id:
            session = db.get(SimulationSession, result.simulation_session_id)
            if session is not None:
                return session
        query = db.query(SimulationSession).filter(SimulationSession.scenario_id == result.scenario_id)
        if result.strategy_model_id is None:
            query = query.filter(SimulationSession.strategy_model_id.is_(None))
        else:
            query = query.filter(SimulationSession.strategy_model_id == result.strategy_model_id)
        return query.order_by(SimulationSession.updated_at.desc(), SimulationSession.created_at.desc()).first()

    def read_report_content(self, result: AnalysisResult) -> str:
        report_path = Path(result.report_path)
        if not report_path.is_absolute():
            report_path = Path(report_path)
        if not report_path.exists():
            raise FileNotFoundError(f"Report file not found at '{report_path}'.")
        return report_path.read_text(encoding="utf-8")

    def regenerate_result(self, db: Session, result: AnalysisResult, session: SimulationSession) -> AnalysisResult:
        metrics = self._build_result_metrics(session)
        report_path = self._report_path_for_session(session)
        report_content = self._render_report_markdown(session, metrics)
        report_path.write_text(report_content, encoding="utf-8")

        result.metrics = metrics
        result.report_path = str(report_path)
        result.completed_at = datetime.now(timezone.utc)
        db.add(result)
        db.commit()
        db.refresh(result)
        return result

    def start(self, db: Session, scenario: Scenario, model: StrategyModel | None) -> SimulationSession:
        session = SimulationSession(
            id=str(uuid4()),
            scenario_id=scenario.id,
            strategy_model_id=None if model is None else model.id,
            status="starting",
            current_round=0,
            phase=self.adapter.phases[0],
            runtime_state={},
        )
        runtime_state = self.adapter.reset(
            session.id,
            scenario={
                "id": scenario.id,
                "name": scenario.name,
                "parameters": scenario.parameters,
                "topology": scenario.topology,
                "attackerConfig": scenario.attacker_config,
                "defenseAssets": scenario.defense_assets,
            },
            model=None
            if model is None
            else {
                "id": model.id,
                "name": model.name,
                "version": model.version,
                "status": model.status,
                "runtimeConfig": model.runtime_config,
                "metrics": model.metrics,
                "artifactPath": model.artifact_path,
            },
        )
        session.status = "running"
        session.current_round = runtime_state["round"]
        session.phase = runtime_state.get("phaseName", self.adapter.phases[runtime_state["phase_index"]])
        session.runtime_state = self._initialize_runtime_metrics(runtime_state)
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def get(self, db: Session, simulation_id: str) -> SimulationSession | None:
        return db.get(SimulationSession, simulation_id)

    def list_sessions(self, db: Session) -> list[SimulationSession]:
        return db.query(SimulationSession).order_by(SimulationSession.updated_at.desc(), SimulationSession.created_at.desc()).all()

    def get_active_session(self, db: Session) -> SimulationSession | None:
        return (
            db.query(SimulationSession)
            .filter(SimulationSession.status == "running")
            .order_by(SimulationSession.updated_at.desc(), SimulationSession.created_at.desc())
            .first()
        )

    def get_latest_result(self, db: Session) -> AnalysisResult | None:
        return db.query(AnalysisResult).order_by(AnalysisResult.completed_at.desc()).first()

    def step(self, db: Session, session: SimulationSession) -> tuple[SimulationSession, list[SimulationEvent]]:
        runtime_state = dict(session.runtime_state)
        step_result = self.adapter.step(session.id, runtime_state)
        session.current_round = runtime_state["round"]
        session.phase = step_result.phase
        runtime_state = self._record_step_metrics(runtime_state, step_result)
        session.runtime_state = {
            **runtime_state,
            "lastStep": {
                "attackerAction": step_result.attacker_action,
                "defenderAction": step_result.defender_action,
                "attackerBelief": step_result.attacker_belief,
                "signal": step_result.signal,
                "payoff": step_result.payoff,
                "metadata": {
                    **(getattr(step_result, "metadata", {}) or {}),
                    "topologyContext": runtime_state.get("topologyContext", {}),
                },
            },
        }
        events = [
            SimulationEvent(
                simulation_session_id=session.id,
                round_index=session.current_round,
                actor=event["actor"],
                level=event["level"],
                message=event["message"],
            )
            for event in step_result.events
        ]
        db.add(session)
        for event in events:
            db.add(event)
        db.commit()
        db.refresh(session)
        for event in events:
            db.refresh(event)
        return session, events

    def pause(self, db: Session, session: SimulationSession) -> SimulationSession:
        self.adapter.pause(session.id)
        session.status = "paused"
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def complete(self, db: Session, session: SimulationSession) -> SimulationSession:
        session.status = "completed"
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def reset(self, db: Session, session: SimulationSession, scenario: Scenario, model: StrategyModel | None) -> SimulationSession:
        self.adapter.release(session.id)
        runtime_state = self.adapter.reset(
            session.id,
            scenario={
                "id": scenario.id,
                "name": scenario.name,
                "parameters": scenario.parameters,
                "topology": scenario.topology,
                "attackerConfig": scenario.attacker_config,
                "defenseAssets": scenario.defense_assets,
            },
            model=None
            if model is None
            else {
                "id": model.id,
                "name": model.name,
                "version": model.version,
                "status": model.status,
                "runtimeConfig": model.runtime_config,
                "metrics": model.metrics,
                "artifactPath": model.artifact_path,
            },
        )
        session.status = "idle"
        session.current_round = 0
        session.phase = runtime_state.get("phaseName", self.adapter.phases[runtime_state["phase_index"]])
        session.runtime_state = self._initialize_runtime_metrics(runtime_state)
        db.query(SimulationEvent).filter(SimulationEvent.simulation_session_id == session.id).delete()
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def list_events(self, db: Session, session: SimulationSession) -> list[SimulationEvent]:
        return (
            db.query(SimulationEvent)
            .filter(SimulationEvent.simulation_session_id == session.id)
            .order_by(SimulationEvent.event_time.asc())
            .all()
        )

    def list_results(self, db: Session) -> list[AnalysisResult]:
        return db.query(AnalysisResult).order_by(AnalysisResult.completed_at.desc()).all()

    def get_result_overview(self, db: Session) -> dict:
        results = self.list_results(db)
        latest_result = results[0] if results else None
        return {
            "latestResultId": None if latest_result is None else latest_result.id,
            "counts": {
                "total": len(results),
                "withModel": sum(1 for result in results if result.strategy_model_id is not None),
                "withoutModel": sum(1 for result in results if result.strategy_model_id is None),
            },
            "results": results,
        }

    def create_result(self, db: Session, session: SimulationSession) -> AnalysisResult:
        metrics = self._build_result_metrics(session)
        report_path = self._report_path_for_session(session)
        report_content = self._render_report_markdown(session, metrics)
        report_path.write_text(report_content, encoding="utf-8")

        result = AnalysisResult(
            simulation_session_id=session.id,
            scenario_id=session.scenario_id,
            strategy_model_id=session.strategy_model_id,
            metrics=metrics,
            report_path=str(report_path),
            completed_at=datetime.now(timezone.utc),
        )
        db.add(result)
        db.commit()
        db.refresh(result)
        return result
