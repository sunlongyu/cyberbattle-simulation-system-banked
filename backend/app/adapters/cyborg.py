from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from inspect import signature
import json
import math
import os
from pathlib import Path
import sys
from threading import Lock
from typing import Any
import warnings

from app.core.config import settings

os.environ.setdefault("GYM_DISABLE_WARNINGS", "1")
os.environ.setdefault("GYM_DISABLE_COMPATIBILITY_WARNING", "1")
warnings.filterwarnings("ignore", category=DeprecationWarning, module=r"gym(\..*)?$")
warnings.filterwarnings("ignore", message=r".*Gym has been unmaintained.*")
warnings.filterwarnings("ignore", category=DeprecationWarning, module=r"gym\.utils\.seeding")
warnings.filterwarnings("ignore", category=DeprecationWarning, message=r".*rng\.randint.*deprecated.*")

try:
    import gym_notices.notices as _gym_notices

    _gym_notices.notices.clear()
except Exception:
    pass


@dataclass
class SimulationStep:
    phase: str
    attacker_action: str
    defender_action: str
    attacker_belief: float
    signal: str
    payoff: dict
    events: list[dict]
    attack_success: bool | None = None
    attack_attempted: bool | None = None
    metadata: dict[str, Any] | None = None


class AdapterError(Exception):
    """Base exception for simulation adapter failures."""


class AdapterConfigurationError(AdapterError):
    """Raised when the selected adapter cannot be configured from the scenario."""


class AdapterRuntimeError(AdapterError):
    """Raised when a live runtime cannot be created or resumed."""


class RuntimeRegistry:
    """Keeps non-serializable live simulator objects outside the database."""

    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}
        self._lock = Lock()

    def set(self, session_id: str, runtime: dict[str, Any]) -> None:
        with self._lock:
            self._items[session_id] = runtime

    def get(self, session_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._items.get(session_id)

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._items.pop(session_id, None)


runtime_registry = RuntimeRegistry()


class CyborgAdapter:
    phases = ["probe", "deception", "belief_update", "attack"]
    backend_name = "base"

    def _clamp(self, value: float, low: float = 0.0, high: float = 1.0) -> float:
        return round(max(low, min(high, value)), 4)

    def reset(self, session_id: str, scenario: dict, model: dict | None) -> dict:
        raise NotImplementedError

    def step(self, session_id: str, runtime_state: dict) -> SimulationStep:
        raise NotImplementedError

    def pause(self, session_id: str) -> None:
        """Optionally react to a paused session."""

    def release(self, session_id: str) -> None:
        runtime_registry.delete(session_id)


class MockCyborgAdapter(CyborgAdapter):
    backend_name = "mock"
    belief_floor = 0.12
    belief_ceiling = 0.82

    def _model_runtime_config(self, model: dict | None) -> dict[str, Any]:
        if not model:
            return {}
        runtime_config = model.get("runtimeConfig")
        if isinstance(runtime_config, dict):
            return runtime_config
        runtime_config = model.get("runtime_config")
        if isinstance(runtime_config, dict):
            return runtime_config
        return {}

    def _model_metrics(self, model: dict | None) -> dict[str, Any]:
        if not model:
            return {}
        metrics = model.get("metrics")
        return metrics if isinstance(metrics, dict) else {}

    def _derive_defense_profile(self, model: dict | None) -> dict[str, float]:
        runtime_config = self._model_runtime_config(model)
        metrics = self._model_metrics(model)
        model_name = str((model or {}).get("name", "")).upper()
        epochs = float(metrics.get("epochs", 0) or runtime_config.get("trainedEpochs", 0) or 0)
        is_mappo = "MAPPO" in model_name or str(runtime_config.get("algorithm", "")).upper() == "MAPPO"

        if is_mappo:
            defense_strength = 0.62 + min(0.18, epochs / 1000 * 0.12)
            deception_strength = 0.68 + min(0.17, epochs / 1000 * 0.1)
            attack_pressure = 0.44 - min(0.12, epochs / 1000 * 0.06)
        else:
            defense_strength = 0.38
            deception_strength = 0.34
            attack_pressure = 0.58

        defense_strength = float(runtime_config.get("defenseStrength", defense_strength))
        deception_strength = float(runtime_config.get("deceptionDefenseBias", deception_strength))
        attack_pressure = float(runtime_config.get("attackPressure", attack_pressure))
        belief_suppression = float(runtime_config.get("beliefSuppression", 0.16 if is_mappo else 0.05))

        return {
            "defenseStrength": round(max(0.1, min(defense_strength, 0.95)), 4),
            "deceptionStrength": round(max(0.05, min(deception_strength, 0.95)), 4),
            "attackPressure": round(max(0.05, min(attack_pressure, 0.9)), 4),
            "beliefSuppression": round(max(0.0, min(belief_suppression, 0.5)), 4),
        }

    def reset(self, session_id: str, scenario: dict, model: dict | None) -> dict:
        defense_profile = self._derive_defense_profile(model)
        return {
            "round": 0,
            "phase_index": 0,
            "scenario": scenario,
            "model": model,
            "belief": 0.58,
            "backend": self.backend_name,
            "cumulative_payoff": {"attacker": 0.0, "defender": 0.0},
            **defense_profile,
        }

    def step(self, session_id: str, runtime_state: dict) -> SimulationStep:
        next_round = runtime_state["round"] + 1
        phase_index = (runtime_state["phase_index"] + 1) % len(self.phases)
        phase_name = self.phases[phase_index]
        belief = float(runtime_state.get("belief", 0.58))
        defense_strength = float(runtime_state.get("defenseStrength", 0.38))
        deception_strength = float(runtime_state.get("deceptionStrength", 0.34))
        attack_pressure = float(runtime_state.get("attackPressure", 0.58))
        belief_suppression = float(runtime_state.get("beliefSuppression", 0.05))
        attack_success = False

        if phase_name == "deception":
            belief = self._clamp(
                belief - (0.08 + deception_strength * 0.08 + belief_suppression * 0.25),
                self.belief_floor,
                self.belief_ceiling,
            )
            attacker_payoff = round(-0.06 - deception_strength * 0.12 + attack_pressure * 0.03, 2)
            defender_payoff = round(0.24 + defense_strength * 0.16, 2)
            attacker_action = "漏洞利用"
            defender_action = "蜜罐伪装"
            signal = "欺骗节点成功吸附攻击流量，攻击信念明显下降"
            attack_attempted = False
        elif phase_name == "belief_update":
            belief = self._clamp(
                belief - (0.03 + belief_suppression * 0.12) + attack_pressure * 0.04,
                self.belief_floor,
                self.belief_ceiling,
            )
            attacker_payoff = round(-0.01 - defense_strength * 0.05 + attack_pressure * 0.04, 2)
            defender_payoff = round(0.18 + defense_strength * 0.14, 2)
            attacker_action = "横向移动"
            defender_action = "信念更新"
            signal = "防御侧完成策略重配置，攻击路径被重新判定为高风险"
            attack_attempted = False
        elif phase_name == "attack":
            attack_attempted = True
            attack_index = ((next_round - 1) // len(self.phases)) + 1
            attack_window = attack_pressure + 0.12 * attack_index
            defense_window = defense_strength * 0.6 + deception_strength * 0.25
            attack_success = attack_window >= defense_window
            belief = self._clamp(
                belief + (0.11 if attack_success else 0.03 - belief_suppression * 0.08),
                self.belief_floor,
                self.belief_ceiling,
            )
            if attack_success:
                attacker_payoff = round(0.18 + attack_pressure * 0.14, 2)
                defender_payoff = round(0.05 + defense_strength * 0.04, 2)
                signal = "部分攻击载荷穿透外层防线，造成有限度影响"
            else:
                attacker_payoff = round(-0.08 + attack_pressure * 0.03, 2)
                defender_payoff = round(0.28 + defense_strength * 0.18, 2)
                signal = "动态隔离联动欺骗节点生效，关键资产未被突破"
            attacker_action = "攻击关键节点"
            defender_action = "动态隔离"
        else:
            belief = self._clamp(
                belief + 0.04 - deception_strength * 0.035 - belief_suppression * 0.05,
                self.belief_floor,
                self.belief_ceiling,
            )
            attacker_payoff = round(0.03 + attack_pressure * 0.04 - defense_strength * 0.08, 2)
            defender_payoff = round(0.14 + defense_strength * 0.12, 2)
            attacker_action = "主机探测"
            defender_action = "情报分析"
            signal = "侦察流量被边界监测与诱导，攻击者未获取稳定高价值情报"
            attack_attempted = False

        runtime_state["round"] = next_round
        runtime_state["phase_index"] = phase_index
        runtime_state["belief"] = belief
        runtime_state["backend"] = self.backend_name
        runtime_state["cumulative_payoff"] = {
            "attacker": runtime_state["cumulative_payoff"]["attacker"] + attacker_payoff,
            "defender": runtime_state["cumulative_payoff"]["defender"] + defender_payoff,
        }

        return SimulationStep(
            phase=phase_name,
            attacker_action=attacker_action,
            defender_action=defender_action,
            attacker_belief=belief,
            signal=signal,
            payoff={"attacker": attacker_payoff, "defender": defender_payoff},
            events=[
                {
                    "actor": "system",
                    "level": "info",
                    "message": f"round {next_round} entered phase {phase_name}: {signal}",
                }
            ],
            attack_success=attack_success,
            attack_attempted=attack_attempted,
        )


class RealCyborgAdapter(CyborgAdapter):
    backend_name = "cyborg"
    attacker_agent_name = "Red"
    defender_agent_name = "Blue"
    attack_stage_names = ["recon", "exploit", "impact", "recovery"]

    def __init__(self) -> None:
        self._cyborg_module_error: Exception | None = None

    def _ensure_import_path(self) -> None:
        source_path = str(settings.cyborg_source_path or "").strip()
        if not source_path:
            return
        resolved = str(Path(source_path).expanduser().resolve())
        if resolved not in sys.path:
            sys.path.insert(0, resolved)

    def is_available(self) -> bool:
        try:
            self._ensure_import_path()
            import_module("CybORG")
            return True
        except Exception as exc:  # pragma: no cover - depends on local install
            self._cyborg_module_error = exc
            return False

    def reset(self, session_id: str, scenario: dict, model: dict | None) -> dict:
        if not self.is_available():
            detail = "CybORG is not installed in the current backend environment."
            raise AdapterConfigurationError(detail) from self._cyborg_module_error

        config = self._get_cyborg_config(scenario)
        policy_model = self._load_policy_model(model)
        env = self._build_runtime(config, policy_model=policy_model)
        controlled_agent = self._resolve_controlled_agent(env, config)
        reset_seed = config.get("seed")
        initial_obs = self._reset_environment(env, controlled_agent, reset_seed)

        runtime_registry.set(
            session_id,
            {
                "env": env,
                "config": config,
                "model": model or {},
                "policy_model": policy_model,
                "attacker_policy_mode": "artifact_backed" if self._supports_attacker_policy(policy_model) else "scenario_agent",
                "controlled_agent": controlled_agent,
                "last_observation": initial_obs,
                "policy_state": {"blocked_ips": [], "last_action": None},
            },
        )

        phase = self._get_phase_name(0, config)
        return {
            "round": 0,
            "phase_index": 0,
            "scenario": scenario,
            "model": model,
            "belief": 0.42,
            "backend": self.backend_name,
            "adapter": {
                "type": self.backend_name,
                "sessionBound": True,
                "entrypoint": self._describe_runtime(config),
                "controlledAgent": controlled_agent,
                "attackerPolicyMode": "artifact_backed" if self._supports_attacker_policy(policy_model) else "scenario_agent",
            },
            "cumulative_payoff": {"attacker": 0.0, "defender": 0.0},
            "lastObservation": self._extract_observation(initial_obs),
            "phaseName": phase,
        }

    def step(self, session_id: str, runtime_state: dict) -> SimulationStep:
        live_runtime = runtime_registry.get(session_id)
        if live_runtime is None:
            raise AdapterRuntimeError(
                "The live CybORG runtime is not available for this session. "
                "Restart the simulation after a backend process restart."
            )

        env = live_runtime["env"]
        config = live_runtime["config"]
        round_index = runtime_state["round"] + 1
        phase_index = round_index % max(len(self._get_phases(config)), 1)

        controlled_agent = live_runtime["controlled_agent"]
        external_action = self._resolve_action(config, live_runtime, runtime_state, controlled_agent)
        step_result = self._step_environment(env, controlled_agent, external_action)
        last_attacker_action = self._resolve_last_action(env, config, role="attacker")
        last_defender_action = self._resolve_last_action(env, config, role="defender")

        reward = self._extract_reward(step_result, controlled_agent, config)
        attacker_reward = float(reward.get("attacker", 0.0))
        defender_reward = float(reward.get("defender", 0.0))
        cumulative = runtime_state.get("cumulative_payoff", {"attacker": 0.0, "defender": 0.0})
        observation = self._extract_observation(step_result)
        outcome = self._evaluate_real_outcome(
            observation=observation,
            phase_name=runtime_state["phaseName"],
            runtime_state=runtime_state,
            attacker_action=last_attacker_action,
            defender_action=last_defender_action,
            raw_reward=reward,
        )
        attacker_utility = float(outcome["payoff"]["attacker"])
        defender_utility = float(outcome["payoff"]["defender"])
        belief = float(outcome["belief"])

        runtime_state["round"] = round_index
        runtime_state["phase_index"] = phase_index
        runtime_state["belief"] = belief
        runtime_state["backend"] = self.backend_name
        runtime_state["phaseName"] = self._get_phase_name(phase_index, config)
        runtime_state["cumulative_payoff"] = {
            "attacker": round(cumulative.get("attacker", 0.0) + attacker_utility, 4),
            "defender": round(cumulative.get("defender", 0.0) + defender_utility, 4),
        }
        runtime_state["lastObservation"] = observation

        live_runtime["last_result"] = step_result
        live_runtime["last_observation"] = runtime_state["lastObservation"]

        event_message = str(outcome["signal"])
        return SimulationStep(
            phase=runtime_state["phaseName"],
            attacker_action=self._stringify_action(last_attacker_action, default="auto_attacker"),
            defender_action=self._stringify_action(last_defender_action, default="auto_defender"),
            attacker_belief=belief,
            signal=event_message,
            payoff={"attacker": attacker_utility, "defender": defender_utility},
            events=[
                {
                    "actor": "system",
                    "level": "info",
                    "message": (
                        f"round {round_index} executed on CybORG backend: {event_message} "
                        f"(raw reward A={attacker_reward}, D={defender_reward})"
                    ),
                }
            ],
            attack_attempted=bool(outcome["attackAttempted"]),
            attack_success=bool(outcome["attackSuccess"]),
            metadata={
                "rawPayoff": {"attacker": attacker_reward, "defender": defender_reward},
                "successState": outcome["successState"],
            },
        )

    def _get_cyborg_config(self, scenario: dict) -> dict[str, Any]:
        config = scenario.get("parameters", {}).get("cyborg")
        if not isinstance(config, dict):
            raise AdapterConfigurationError(
                "Scenario parameters must include a 'cyborg' object when the CybORG backend is enabled."
            )
        if "environment" not in config:
            raise AdapterConfigurationError("Scenario parameters.cyborg.environment is required.")
        return config

    def _build_runtime(self, config: dict[str, Any], policy_model: dict[str, Any] | None = None) -> Any:
        self._ensure_import_path()
        if "scenario_generator" in config:
            return self._build_cyborg_env(config, policy_model=policy_model or {})

        env_spec = config["environment"]
        if isinstance(env_spec, str):
            return self._instantiate_object({"path": env_spec})
        if not isinstance(env_spec, dict):
            raise AdapterConfigurationError("Scenario parameters.cyborg.environment must be a string or object.")
        return self._instantiate_object(env_spec)

    def _build_cyborg_env(self, config: dict[str, Any], policy_model: dict[str, Any]) -> Any:
        cyborg_cls = self._import_target("CybORG:CybORG")
        scenario_generator = self._instantiate_object(config["scenario_generator"])
        agents = self._build_agents(
            config.get("agents", {}),
            policy_model=policy_model,
            attacker_agent_name=self._get_attacker_agent(config),
        )
        environment_name = str(config.get("environment", "sim"))
        env_config = config.get("env_config")
        seed = config.get("seed")
        return self._call_without_gym_warnings(
            cyborg_cls,
            scenario_generator=scenario_generator,
            environment=environment_name,
            env_config=env_config,
            agents=agents or None,
            seed=seed,
        )

    def _build_agents(self, agents_config: dict[str, Any], policy_model: dict[str, Any], attacker_agent_name: str) -> dict[str, Any]:
        agents: dict[str, Any] = {}
        for agent_name, spec in agents_config.items():
            if isinstance(spec, dict):
                agents[agent_name] = self._instantiate_object(spec)
            elif isinstance(spec, str):
                agents[agent_name] = self._import_target(spec)
            else:
                agents[agent_name] = spec
        if self._supports_attacker_policy(policy_model):
            agents[attacker_agent_name] = self._build_artifact_backed_red_agent(policy_model, attacker_agent_name)
        return agents

    def _supports_attacker_policy(self, policy_model: dict[str, Any]) -> bool:
        if not isinstance(policy_model, dict):
            return False
        rollout_summary = policy_model.get("rolloutSummary", {})
        checkpoint = rollout_summary.get("checkpoint", {}) if isinstance(rollout_summary, dict) else {}
        actor_heads = checkpoint.get("actorHeads", {}) if isinstance(checkpoint, dict) else {}
        attacker_head = {}
        if isinstance(actor_heads, dict):
            attacker_head = actor_heads.get("attacker", {}) or actor_heads.get("attacker_proxy", {})
        return all(key in attacker_head for key in ("W1", "B1", "W2", "B2"))

    def _build_artifact_backed_red_agent(self, policy_model: dict[str, Any], actor_name: str) -> Any:
        BaseAgent = self._import_target("CybORG.Agents.SimpleAgents.BaseAgent:BaseAgent")
        adapter = self

        class ArtifactBackedRedAgent(BaseAgent):
            def __init__(self, name: str, np_random=None):
                super().__init__(name=name, np_random=np_random)
                self.policy_model = policy_model
                self.agent_state = {
                    "round": 0,
                    "scanned_subnets": [],
                    "scanned_ips": [],
                    "exploited_ips": [],
                    "escalated_hosts": [],
                    "host_ip_map": {},
                    "last_host": None,
                    "last_ip": None,
                    "last_stage": None,
                }

            def train(self, results: Any):
                return None

            def end_episode(self):
                self.agent_state = {
                    "round": 0,
                    "scanned_subnets": [],
                    "scanned_ips": [],
                    "exploited_ips": [],
                    "escalated_hosts": [],
                    "host_ip_map": {},
                    "last_host": None,
                    "last_ip": None,
                    "last_stage": None,
                }

            def set_initial_values(self, action_space, observation):
                return None

            def get_action(self, observation, action_space):
                self.agent_state["round"] = int(self.agent_state.get("round", 0) or 0) + 1
                return adapter._select_mappo_red_action(
                    actor=self.name,
                    action_space=action_space,
                    observation=observation,
                    attacker_state=self.agent_state,
                    policy_model=self.policy_model,
                )

        return ArtifactBackedRedAgent(name=actor_name)

    def _instantiate_object(self, spec: dict[str, Any]) -> Any:
        path = spec.get("path")
        if not path:
            module_name = spec.get("module")
            attr_name = spec.get("class") or spec.get("callable")
            if not module_name or not attr_name:
                raise AdapterConfigurationError("Object specs must define either 'path' or 'module' plus 'class'.")
            path = f"{module_name}:{attr_name}"

        target = self._import_target(path)
        kwargs = self._expand_spec_value(spec.get("kwargs", {}))
        args = self._expand_spec_value(spec.get("args", []))

        nested_specs = spec.get("factory_kwargs", {})
        if nested_specs:
            kwargs = {
                **kwargs,
                **{key: self._instantiate_object(value) if isinstance(value, dict) else value for key, value in nested_specs.items()},
            }

        if spec.get("instantiate", True):
            instance = target(*args, **kwargs)
            return self._prepare_runtime_object(instance)
        return target

    def _expand_spec_value(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {key: self._expand_spec_value(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._expand_spec_value(item) for item in value]
        if isinstance(value, str):
            source_path = str(settings.cyborg_source_path or "").strip()
            if source_path:
                return value.replace("${CYBORG_SOURCE_PATH}", source_path)
        return value

    def _prepare_runtime_object(self, instance: Any) -> Any:
        scenario = getattr(instance, "scenario", None)
        agents = getattr(scenario, "agents", None)
        if isinstance(agents, dict):
            for agent in agents.values():
                agent_type = getattr(agent, "agent_type", None)
                if hasattr(agent_type, "np_random"):
                    setattr(agent_type, "np_random", None)
        return instance

    def _import_target(self, path: str) -> Any:
        self._ensure_import_path()
        module_name, _, attr_path = path.partition(":")
        if not module_name or not attr_path:
            raise AdapterConfigurationError(f"Invalid import path '{path}'. Use 'package.module:ClassName'.")

        module = import_module(module_name)
        target: Any = module
        for attr in attr_path.split("."):
            target = getattr(target, attr)
        return target

    def _call_optional(self, obj: Any, method_name: str) -> Any:
        method = getattr(obj, method_name, None)
        if callable(method):
            return method()
        return None

    def _get_phases(self, config: dict[str, Any]) -> list[str]:
        phases = config.get("phases")
        if isinstance(phases, list) and phases:
            return [str(item) for item in phases]
        return self.phases

    def _get_phase_name(self, phase_index: int, config: dict[str, Any]) -> str:
        phases = self._get_phases(config)
        return phases[phase_index % len(phases)]

    def _resolve_action(
        self,
        config: dict[str, Any],
        live_runtime: dict[str, Any],
        runtime_state: dict,
        actor: str,
    ) -> Any:
        policy_spec = (
            config.get(f"{actor}_policy")
            or config.get("policies", {}).get(actor)
            or config.get("policies", {}).get(self._role_for_agent(config, actor))
        )
        if policy_spec:
            policy = self._instantiate_object(policy_spec) if isinstance(policy_spec, dict) else self._import_target(policy_spec)
            if callable(policy):
                return policy(
                    observation=live_runtime.get("last_observation"),
                    runtime_state=runtime_state,
                    actor=actor,
                    model=live_runtime.get("model"),
                )

        if actor == live_runtime.get("controlled_agent"):
            model_action = self._resolve_model_action(live_runtime, runtime_state, actor)
            if model_action is not None:
                return model_action
            return None

        action_space = self._extract_action_space(live_runtime["env"], actor)
        return self._select_default_action(action_space)

    def _resolve_model_action(self, live_runtime: dict[str, Any], runtime_state: dict, actor: str) -> Any:
        model = live_runtime.get("model") or {}
        runtime_config = model.get("runtimeConfig") if isinstance(model.get("runtimeConfig"), dict) else {}
        algorithm = str(runtime_config.get("algorithm", model.get("name", ""))).upper()
        if "MAPPO" not in algorithm:
            return None

        action_space = self._extract_action_space(live_runtime["env"], actor)
        if not isinstance(action_space, dict):
            return None
        observation = live_runtime.get("last_observation")
        return self._select_mappo_blue_action(
            actor=actor,
            action_space=action_space,
            observation=observation,
            runtime_state=runtime_state,
            policy_state=live_runtime.setdefault("policy_state", {"blocked_ips": [], "last_action": None}),
            policy_model=live_runtime.get("policy_model") or {},
        )

    def _load_policy_model(self, model: dict | None) -> dict[str, Any]:
        if not isinstance(model, dict):
            return {}
        artifact_path = str(model.get("artifactPath", "") or "").strip()
        if not artifact_path:
            return {}
        path = Path(artifact_path)
        if not path.exists():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        policy_model = payload.get("policyModel", {})
        return policy_model if isinstance(policy_model, dict) else {}

    def _select_mappo_blue_action(
        self,
        actor: str,
        action_space: dict[str, Any],
        observation: Any,
        runtime_state: dict[str, Any],
        policy_state: dict[str, Any],
        policy_model: dict[str, Any],
    ) -> Any:
        session = self._first_valid_option(action_space.get("session", {}), default=0)
        hostnames = self._valid_values(action_space.get("hostname", {}))
        suspicious_ips = self._extract_suspicious_ips(observation)
        suspicious_hosts = self._extract_suspicious_hosts(observation)
        valid_ips = self._valid_values(action_space.get("ip_address", {}))
        target_ip = next((ip for ip in suspicious_ips if ip in valid_ips), None) or self._first_valid_option(
            action_space.get("ip_address", {}),
            default=None,
        )
        action_options = action_space.get("action", {})

        # Prefer blocking suspicious IPs early; escalate to retake/remove after repeated pressure.
        block_cls = self._find_action_class(action_options, "BlockTraffic")
        retake_cls = self._find_action_class(action_options, "RetakeControl")
        remove_cls = self._find_action_class(action_options, "RemoveOtherSessions")
        allow_cls = self._find_action_class(action_options, "AllowTraffic")
        sleep_cls = self._find_action_class(action_options, "Sleep")
        analyse_cls = self._find_action_class(action_options, "Analyse")
        remove_host_cls = self._find_action_class(action_options, "Remove")
        restore_cls = self._find_action_class(action_options, "Restore")
        misinform_cls = self._find_action_class(action_options, "Misinform")
        decoy_cls = self._find_action_class(action_options, "DecoyApache")

        blocked_ips = policy_state.setdefault("blocked_ips", [])
        round_index = int(runtime_state.get("round", 0))

        if analyse_cls is not None or remove_host_cls is not None or restore_cls is not None:
            return self._select_mappo_host_defense_action(
                actor=actor,
                session=session,
                hostnames=hostnames,
                suspicious_hosts=suspicious_hosts,
                policy_state=policy_state,
                round_index=round_index,
                policy_model=policy_model,
                analyse_cls=analyse_cls,
                remove_cls=remove_host_cls,
                restore_cls=restore_cls,
                misinform_cls=misinform_cls,
                decoy_cls=decoy_cls,
                sleep_cls=sleep_cls,
            )

        network_weights = policy_model.get("networkActionWeights", {}) if isinstance(policy_model, dict) else {}
        scalers = policy_model.get("scalers", {}) if isinstance(policy_model, dict) else {}
        training_factor = float(scalers.get("trainingFactor", 0.5) or 0.5)

        candidates: list[tuple[float, str, Any]] = []
        if block_cls is not None and target_ip is not None:
            score = self._score_weighted_action(
                network_weights.get("BlockTraffic", {}),
                {
                    "suspicious_ip": 1.0,
                    "round_late_bonus": 1.0 if round_index >= 2 else 0.0,
                    "training_factor": training_factor,
                },
            )
            candidates.append((score, "BlockTraffic", block_cls(agent=actor, session=session, ip_address=target_ip)))
        if retake_cls is not None and target_ip is not None:
            score = self._score_weighted_action(
                network_weights.get("RetakeControl", {}),
                {
                    "suspicious_ip": 1.0,
                    "round_late_bonus": 1.0 if round_index >= 1 else 0.0,
                    "training_factor": training_factor,
                },
            )
            candidates.append((score, "RetakeControl", retake_cls(agent=actor, session=session, ip_address=target_ip)))
        if remove_cls is not None:
            score = self._score_weighted_action(
                network_weights.get("RemoveOtherSessions", {}),
                {
                    "round_late_bonus": 1.0 if round_index >= 1 else 0.0,
                    "training_factor": training_factor,
                },
            )
            candidates.append((score, "RemoveOtherSessions", remove_cls(agent=actor, session=session)))
        if allow_cls is not None and blocked_ips and target_ip is None:
            allow_ip = blocked_ips[0]
            score = self._score_weighted_action(network_weights.get("AllowTraffic", {}), {})
            candidates.append((score, "AllowTraffic", allow_cls(agent=actor, session=session, ip_address=allow_ip)))
        if sleep_cls is not None:
            score = self._score_weighted_action(network_weights.get("Sleep", {"base": 0.01}), {})
            candidates.append((score, "Sleep", sleep_cls()))
        if not candidates:
            return None
        score, action_name, action = max(candidates, key=lambda item: item[0])
        if action_name == "BlockTraffic" and target_ip is not None and target_ip not in blocked_ips:
            blocked_ips.append(target_ip)
        if action_name == "AllowTraffic" and blocked_ips:
            blocked_ips.pop(0)
        policy_state["last_action"] = action_name
        policy_state["last_score"] = round(score, 4)
        return action

    def _attacker_stage_scores(self, checkpoint: dict[str, Any], feature_vector: list[float]) -> dict[str, float]:
        attack_stage_order = checkpoint.get("attackStageOrder", []) if isinstance(checkpoint, dict) else []
        if not isinstance(attack_stage_order, list):
            return {}
        actor_heads = checkpoint.get("actorHeads", {}) if isinstance(checkpoint, dict) else {}
        attacker_head = {}
        if isinstance(actor_heads, dict):
            attacker_head = actor_heads.get("attacker", {}) or actor_heads.get("attacker_proxy", {})
        if all(key in attacker_head for key in ("W1", "B1", "W2", "B2")):
            _, logits = self._mlp_forward(
                attacker_head.get("W1", []),
                attacker_head.get("B1", []),
                attacker_head.get("W2", []),
                attacker_head.get("B2", []),
                feature_vector,
            )
            if isinstance(logits, list):
                probabilities = self._stable_softmax_list(logits)
                return {
                    str(stage_name): float(probabilities[index])
                    for index, stage_name in enumerate(attack_stage_order)
                    if index < len(probabilities)
                }
        return {}

    def _update_red_agent_state(self, attacker_state: dict[str, Any], observation: Any) -> None:
        if not isinstance(observation, dict):
            return
        success_value = observation.get("success")
        last_ip = attacker_state.get("last_ip")
        if last_ip is not None:
            if success_value is True:
                discovered_hosts = [
                    value.get("System info", {}).get("Hostname")
                    for key, value in observation.items()
                    if key != "success" and isinstance(value, dict)
                ]
                discovered_hosts = [host for host in discovered_hosts if host]
                if discovered_hosts:
                    attacker_state.setdefault("host_ip_map", {})[str(discovered_hosts[0])] = last_ip
            else:
                attacker_state["escalated_hosts"] = []
            attacker_state["last_ip"] = None
        last_host = attacker_state.get("last_host")
        if last_host is not None:
            if success_value is False:
                if last_host in attacker_state.get("escalated_hosts", []):
                    attacker_state["escalated_hosts"].remove(last_host)
                host_ip_map = attacker_state.get("host_ip_map", {})
                exploited_ips = attacker_state.get("exploited_ips", [])
                if last_host in host_ip_map and host_ip_map[last_host] in exploited_ips:
                    exploited_ips.remove(host_ip_map[last_host])
            attacker_state["last_host"] = None

    def _select_mappo_red_action(
        self,
        actor: str,
        action_space: dict[str, Any],
        observation: Any,
        attacker_state: dict[str, Any],
        policy_model: dict[str, Any],
    ) -> Any:
        self._update_red_agent_state(attacker_state, observation)
        session = self._first_valid_option(action_space.get("session", {}), default=0)
        rollout_summary = policy_model.get("rolloutSummary", {}) if isinstance(policy_model, dict) else {}
        checkpoint = rollout_summary.get("checkpoint", {}) if isinstance(rollout_summary, dict) else {}
        node_policies = rollout_summary.get("nodePolicies", {}) if isinstance(rollout_summary, dict) else {}
        stage_names = checkpoint.get("attackStageOrder", self.attack_stage_names) if isinstance(checkpoint, dict) else self.attack_stage_names
        action_options = action_space.get("action", {})
        discover_remote_cls = self._find_action_class(action_options, "DiscoverRemoteSystems")
        discover_services_cls = self._find_action_class(action_options, "DiscoverNetworkServices")
        exploit_cls = self._find_action_class(action_options, "ExploitRemoteService")
        privilege_cls = self._find_action_class(action_options, "PrivilegeEscalate")
        impact_cls = self._find_action_class(action_options, "Impact")
        sleep_cls = self._find_action_class(action_options, "Sleep")

        hostnames = [str(host) for host in self._valid_values(action_space.get("hostname", {})) if str(host).lower() != "defender"]
        subnets = [subnet for subnet in self._valid_values(action_space.get("subnet", {}))]
        ip_addresses = [ip for ip in self._valid_values(action_space.get("ip_address", {}))]
        scanned_subnets = attacker_state.setdefault("scanned_subnets", [])
        scanned_ips = attacker_state.setdefault("scanned_ips", [])
        exploited_ips = attacker_state.setdefault("exploited_ips", [])
        escalated_hosts = attacker_state.setdefault("escalated_hosts", [])
        host_ip_map = attacker_state.setdefault("host_ip_map", {})

        best_host = next(iter(hostnames), None)
        best_stage_scores: dict[str, float] = {}
        best_value = -1.0
        for host_name in hostnames:
            host_policy = next(
                (
                    item
                    for item in node_policies.values()
                    if isinstance(item, dict) and str(item.get("compiledHostname", "")) == host_name
                ),
                {},
            )
            feature_vector = self._policy_feature_vector(
                host_name=host_name,
                host_policy=host_policy if isinstance(host_policy, dict) else {},
                suspicious_target=host_name,
                analysed_hosts=[],
                hardened_hosts=[],
                round_index=int(attacker_state.get("round", 0) or 0),
            )
            stage_scores = self._attacker_stage_scores(checkpoint, feature_vector)
            stage_bias = host_policy.get("attackerStageBias", {}) if isinstance(host_policy, dict) else {}
            for stage_name in list(stage_scores.keys()):
                stage_scores[stage_name] = round(float(stage_scores[stage_name]) + float(stage_bias.get(stage_name, 0.0) or 0.0), 4)
            impact_weight = float(stage_scores.get("impact", 0.0)) + float(host_policy.get("valueEstimate", 0.0) or 0.0)
            if impact_weight > best_value:
                best_value = impact_weight
                best_host = host_name
                best_stage_scores = stage_scores

        ordered_stages = sorted(stage_names, key=lambda stage_name: best_stage_scores.get(stage_name, 0.0), reverse=True)
        target_ip = host_ip_map.get(best_host) if best_host else None
        if target_ip not in ip_addresses:
            target_ip = next((ip for ip in ip_addresses if ip not in scanned_ips), next(iter(ip_addresses), None))

        for stage_name in ordered_stages:
            if stage_name == "recon":
                for subnet in subnets:
                    if subnet in scanned_subnets:
                        continue
                    scanned_subnets.append(subnet)
                    attacker_state["last_stage"] = "recon"
                    if discover_remote_cls is not None:
                        return discover_remote_cls(agent=actor, session=session, subnet=subnet)
                if discover_services_cls is not None and target_ip is not None and target_ip not in scanned_ips:
                    scanned_ips.append(target_ip)
                    attacker_state["last_stage"] = "recon"
                    return discover_services_cls(agent=actor, session=session, ip_address=target_ip)
            elif stage_name == "exploit":
                if exploit_cls is not None and target_ip is not None and target_ip not in exploited_ips:
                    exploited_ips.append(target_ip)
                    attacker_state["last_ip"] = target_ip
                    attacker_state["last_stage"] = "exploit"
                    return exploit_cls(agent=actor, session=session, ip_address=target_ip)
            elif stage_name == "impact":
                if impact_cls is not None and best_host is not None and best_host in hostnames:
                    attacker_state["last_host"] = best_host
                    attacker_state["last_stage"] = "impact"
                    return impact_cls(agent=actor, session=session, hostname=best_host)
                if privilege_cls is not None and best_host is not None and best_host not in escalated_hosts:
                    escalated_hosts.append(best_host)
                    attacker_state["last_host"] = best_host
                    attacker_state["last_stage"] = "impact"
                    return privilege_cls(agent=actor, session=session, hostname=best_host)
            elif stage_name == "recovery":
                if privilege_cls is not None and best_host is not None and best_host not in escalated_hosts:
                    escalated_hosts.append(best_host)
                    attacker_state["last_host"] = best_host
                    attacker_state["last_stage"] = "recovery"
                    return privilege_cls(agent=actor, session=session, hostname=best_host)
                if exploit_cls is not None and target_ip is not None:
                    attacker_state["last_ip"] = target_ip
                    attacker_state["last_stage"] = "recovery"
                    return exploit_cls(agent=actor, session=session, ip_address=target_ip)

        if discover_services_cls is not None and target_ip is not None:
            attacker_state["last_stage"] = "fallback_recon"
            return discover_services_cls(agent=actor, session=session, ip_address=target_ip)
        if discover_remote_cls is not None and subnets:
            attacker_state["last_stage"] = "fallback_recon"
            return discover_remote_cls(agent=actor, session=session, subnet=subnets[0])
        if sleep_cls is not None:
            attacker_state["last_stage"] = "sleep"
            return sleep_cls()
        return self._select_default_action(action_space)

    def _select_mappo_host_defense_action(
        self,
        actor: str,
        session: int,
        hostnames: list[Any],
        suspicious_hosts: list[str],
        policy_state: dict[str, Any],
        round_index: int,
        policy_model: dict[str, Any],
        analyse_cls: Any,
        remove_cls: Any,
        restore_cls: Any,
        misinform_cls: Any,
        decoy_cls: Any,
        sleep_cls: Any,
    ) -> Any:
        analysed_hosts = policy_state.setdefault("analysed_hosts", [])
        hardened_hosts = policy_state.setdefault("hardened_hosts", [])
        suspicious_target = next((host for host in suspicious_hosts if host in hostnames), None)
        candidate_hosts = [host for host in hostnames if str(host).lower() != "defender"] or hostnames
        host_weights = policy_model.get("hostActionWeights", {}) if isinstance(policy_model, dict) else {}
        rollout_summary = policy_model.get("rolloutSummary", {}) if isinstance(policy_model, dict) else {}
        node_policies = rollout_summary.get("nodePolicies", {}) if isinstance(rollout_summary, dict) else {}
        checkpoint = rollout_summary.get("checkpoint", {}) if isinstance(rollout_summary, dict) else {}
        scalers = policy_model.get("scalers", {}) if isinstance(policy_model, dict) else {}
        industrial_factor = float(scalers.get("industrialFactor", 0.0) or 0.0)
        exposure_factor = float(scalers.get("topologyExposureFactor", 0.0) or 0.0)
        training_factor = float(scalers.get("trainingFactor", 0.5) or 0.5)

        candidates: list[tuple[float, str, str, Any]] = []
        for host in candidate_hosts:
            host_name = str(host)
            host_policy = next(
                (
                    item
                    for item in node_policies.values()
                    if isinstance(item, dict) and str(item.get("compiledHostname", "")) == host_name
                ),
                {},
            )
            host_action_bias = host_policy.get("hostActionBias", {}) if isinstance(host_policy, dict) else {}
            value_estimate = float(host_policy.get("valueEstimate", 0.0) or 0.0)
            feature_vector = self._policy_feature_vector(
                host_name=host_name,
                host_policy=host_policy if isinstance(host_policy, dict) else {},
                suspicious_target=suspicious_target,
                analysed_hosts=analysed_hosts,
                hardened_hosts=hardened_hosts,
                round_index=round_index,
            )
            checkpoint_actor_scores = self._checkpoint_actor_scores(checkpoint, feature_vector)
            checkpoint_value = self._checkpoint_critic_value(checkpoint, feature_vector, policy_model)
            features = {
                "suspicious_host": 1.0 if suspicious_target == host_name else 0.0,
                "high_value_target": 1.0 if any(token in host_name.lower() for token in ("enterprise", "op", "ccs", "rtu", "plc")) else 0.0,
                "not_analysed": 1.0 if host_name not in analysed_hosts else 0.0,
                "already_hardened_penalty": 1.0 if host_name in hardened_hosts else 0.0,
                "industrial_service_bonus": industrial_factor,
                "edge_exposure_bonus": exposure_factor,
                "recent_attack_bonus": 1.0 if suspicious_target == host_name else 0.0,
                "round_late_bonus": 1.0 if round_index >= 3 else 0.0,
                "training_factor": training_factor,
                "value_estimate": max(value_estimate, checkpoint_value),
            }
            if analyse_cls is not None:
                score = self._score_weighted_action(host_weights.get("Analyse", {}), features) + float(host_action_bias.get("Analyse", 0.0) or 0.0) + checkpoint_actor_scores.get("Analyse", 0.0)
                candidates.append((score, "Analyse", host_name, analyse_cls(agent=actor, session=session, hostname=host_name)))
            if misinform_cls is not None:
                score = self._score_weighted_action(host_weights.get("Misinform", {}), features) + float(host_action_bias.get("Misinform", 0.0) or 0.0) + checkpoint_actor_scores.get("Misinform", 0.0)
                candidates.append((score, "Misinform", host_name, misinform_cls(agent=actor, session=session, hostname=host_name)))
            if remove_cls is not None:
                score = self._score_weighted_action(host_weights.get("Remove", {}), features) + float(host_action_bias.get("Remove", 0.0) or 0.0) + checkpoint_actor_scores.get("Remove", 0.0)
                candidates.append((score, "Remove", host_name, remove_cls(agent=actor, session=session, hostname=host_name)))
            if decoy_cls is not None:
                score = self._score_weighted_action(host_weights.get("DecoyApache", {}), features) + float(host_action_bias.get("DecoyApache", 0.0) or 0.0) + checkpoint_actor_scores.get("DecoyApache", 0.0)
                candidates.append((score, "DecoyApache", host_name, decoy_cls(agent=actor, session=session, hostname=host_name)))
            if restore_cls is not None:
                score = self._score_weighted_action(host_weights.get("Restore", {}), features) + float(host_action_bias.get("Restore", 0.0) or 0.0) + checkpoint_actor_scores.get("Restore", 0.0)
                candidates.append((score, "Restore", host_name, restore_cls(agent=actor, session=session, hostname=host_name)))
        if sleep_cls is not None:
            candidates.append((self._score_weighted_action(host_weights.get("Sleep", {"base": 0.01}), {}), "Sleep", "", sleep_cls()))
        if not candidates:
            return None
        score, action_name, target_host, action = max(candidates, key=lambda item: item[0])
        if action_name == "Analyse" and target_host and target_host not in analysed_hosts:
            analysed_hosts.append(target_host)
        if action_name == "Misinform" and target_host and target_host not in hardened_hosts:
            hardened_hosts.append(target_host)
        policy_state["last_action"] = action_name
        policy_state["last_score"] = round(score, 4)
        policy_state["last_target"] = target_host
        return action

    def _policy_feature_vector(
        self,
        host_name: str,
        host_policy: dict[str, Any],
        suspicious_target: str | None,
        analysed_hosts: list[Any],
        hardened_hosts: list[Any],
        round_index: int,
    ) -> list[float]:
        zone = str(host_policy.get("sourceZone", "")).lower()
        source_type = str(host_policy.get("sourceType", "")).lower()
        if not zone:
            lower = host_name.lower()
            if any(token in lower for token in ("ccs", "enterprise")):
                zone = "core"
            elif any(token in lower for token in ("rtu", "plc", "ics", "op")):
                zone = "operational"
            else:
                zone = "user"
        if not source_type:
            lower = host_name.lower()
            if any(token in lower for token in ("ccs", "enterprise", "scada")):
                source_type = "control-center"
            elif any(token in lower for token in ("rtu", "plc", "ics")):
                source_type = "rtu"
            else:
                source_type = "workstation"
        lower = host_name.lower()
        return [
            1.0 if zone == "core" else 0.0,
            1.0 if zone == "operational" else 0.0,
            1.0 if zone == "user" else 0.0,
            1.0 if source_type in {"control-center", "scada"} else 0.0,
            1.0 if source_type in {"rtu", "plc", "ics"} else 0.0,
            float(host_policy.get("neighborDensity", 0.0) or 0.0),
            1.0 if bool(host_policy.get("hasOtService")) or "otservice" in ",".join(str(item).lower() for item in host_policy.get("services", [])) else 0.0,
            1.0 if suspicious_target == host_name else 0.0,
            min(1.0, round_index / 4),
            1.0,
        ]

    def _tanh(self, value: float) -> float:
        return math.tanh(value)

    def _stable_softmax_list(self, values: list[float]) -> list[float]:
        if not values:
            return []
        max_value = max(values)
        exp_values = [math.exp(value - max_value) for value in values]
        total = sum(exp_values) or 1.0
        return [item / total for item in exp_values]

    def _mlp_forward(self, layer1_weights: list[Any], layer1_biases: list[Any], layer2_weights: list[Any], layer2_biases: list[Any] | float, feature_vector: list[float]) -> tuple[list[float], list[float] | float]:
        hidden: list[float] = []
        for weights, bias in zip(layer1_weights, layer1_biases):
            if not isinstance(weights, list):
                continue
            hidden.append(self._tanh(sum(float(weight) * float(feature) for weight, feature in zip(weights, feature_vector)) + float(bias)))
        if isinstance(layer2_biases, list):
            outputs: list[float] = []
            for weights, bias in zip(layer2_weights, layer2_biases):
                if not isinstance(weights, list):
                    continue
                outputs.append(round(sum(float(weight) * float(hidden_value) for weight, hidden_value in zip(weights, hidden)) + float(bias), 4))
            return hidden, outputs
        output = round(sum(float(weight) * float(hidden_value) for weight, hidden_value in zip(layer2_weights, hidden)) + float(layer2_biases), 4)
        return hidden, output

    def _critic_feature_vector(self, feature_vector: list[float], policy_model: dict[str, Any]) -> list[float]:
        topology_bias = policy_model.get("topologyBias", {}) if isinstance(policy_model, dict) else {}
        return list(feature_vector) + [
            float(topology_bias.get("coreNodeRatio", 0.0) or 0.0),
            float(topology_bias.get("operationalNodeRatio", 0.0) or 0.0),
            float(topology_bias.get("edgeDensity", 0.0) or 0.0),
            float(topology_bias.get("industrialServiceRatio", 0.0) or 0.0),
        ]

    def _checkpoint_actor_scores(self, checkpoint: dict[str, Any], feature_vector: list[float]) -> dict[str, float]:
        action_order = checkpoint.get("actionOrder", []) if isinstance(checkpoint, dict) else []
        if not isinstance(action_order, list):
            return {}
        actor_heads = checkpoint.get("actorHeads", {}) if isinstance(checkpoint, dict) else {}
        defender_head = actor_heads.get("defender", {}) if isinstance(actor_heads, dict) else {}
        if all(key in defender_head for key in ("W1", "B1", "W2", "B2")):
            _, logits = self._mlp_forward(
                defender_head.get("W1", []),
                defender_head.get("B1", []),
                defender_head.get("W2", []),
                defender_head.get("B2", []),
                feature_vector,
            )
            if isinstance(logits, list):
                return {
                    str(action_name): float(logits[index])
                    for index, action_name in enumerate(action_order)
                    if index < len(logits)
                }
            return {}
        if all(key in checkpoint for key in ("actorW1", "actorB1", "actorW2", "actorB2")):
            _, logits = self._mlp_forward(
                checkpoint.get("actorW1", []),
                checkpoint.get("actorB1", []),
                checkpoint.get("actorW2", []),
                checkpoint.get("actorB2", []),
                feature_vector,
            )
            if isinstance(logits, list):
                return {
                    str(action_name): float(logits[index])
                    for index, action_name in enumerate(action_order)
                    if index < len(logits)
                }
            return {}
        actor_weights = checkpoint.get("actorWeights", []) if isinstance(checkpoint, dict) else []
        if not isinstance(actor_weights, list):
            return {}
        scores: dict[str, float] = {}
        for index, action_name in enumerate(action_order):
            if index >= len(actor_weights):
                continue
            weights = actor_weights[index]
            if not isinstance(weights, list):
                continue
            scores[str(action_name)] = round(sum(float(w) * float(f) for w, f in zip(weights, feature_vector)), 4)
        return scores

    def _checkpoint_critic_value(self, checkpoint: dict[str, Any], feature_vector: list[float], policy_model: dict[str, Any] | None = None) -> float:
        critic_input = feature_vector
        if isinstance(policy_model, dict) and checkpoint.get("criticFeatureNames"):
            critic_input = self._critic_feature_vector(feature_vector, policy_model)
        if all(key in checkpoint for key in ("criticW1", "criticB1", "criticW2", "criticB2")):
            _, value = self._mlp_forward(
                checkpoint.get("criticW1", []),
                checkpoint.get("criticB1", []),
                checkpoint.get("criticW2", []),
                checkpoint.get("criticB2", 0.0),
                critic_input,
            )
            return float(value) if not isinstance(value, list) else 0.0
        weights = checkpoint.get("criticWeights", []) if isinstance(checkpoint, dict) else []
        if not isinstance(weights, list):
            return 0.0
        return round(sum(float(w) * float(f) for w, f in zip(weights, critic_input)), 4)

    def _score_weighted_action(self, weights: dict[str, Any], features: dict[str, float]) -> float:
        score = float(weights.get("base", 0.0) or 0.0)
        for feature_name, feature_value in features.items():
            weight = float(weights.get(feature_name, 0.0) or 0.0)
            score += weight * float(feature_value)
        return round(score, 4)

    def _extract_suspicious_ips(self, observation: Any) -> list[Any]:
        if not isinstance(observation, dict):
            return []
        suspicious_ips: list[Any] = []
        for host_name, host_value in observation.items():
            if host_name == "success" or not isinstance(host_value, dict):
                continue
            interfaces = host_value.get("Interface", [])
            if not interfaces:
                continue
            network_connections = interfaces[0].get("NetworkConnections", [])
            for connection in network_connections:
                if not isinstance(connection, dict):
                    continue
                remote_address = connection.get("remote_address")
                if remote_address is not None and remote_address not in suspicious_ips:
                    suspicious_ips.append(remote_address)
        return suspicious_ips

    def _extract_suspicious_hosts(self, observation: Any) -> list[str]:
        if not isinstance(observation, dict):
            return []
        return [str(host_name) for host_name in observation.keys() if host_name != "success"]

    def _first_non_defender_host(self, hostnames: list[Any]) -> str | None:
        for hostname in hostnames:
            host_name = str(hostname)
            if host_name.lower() != "defender":
                return host_name
        return str(hostnames[0]) if hostnames else None

    def _valid_values(self, options: Any) -> list[Any]:
        if isinstance(options, dict):
            return [key for key, allowed in options.items() if allowed]
        if isinstance(options, (list, tuple)):
            return list(options)
        return []

    def _first_valid_option(self, options: Any, default: Any = None) -> Any:
        values = self._valid_values(options)
        return values[0] if values else default

    def _find_action_class(self, action_options: Any, class_name: str) -> Any:
        if not isinstance(action_options, dict):
            return None
        for action_class, allowed in action_options.items():
            if not allowed:
                continue
            if getattr(action_class, "__name__", "") == class_name:
                return action_class
        return None

    def _extract_action_space(self, env: Any, actor: str) -> Any:
        candidate_methods = ["get_action_space", "action_space", "get_action_mask"]
        for name in candidate_methods:
            method = getattr(env, name, None)
            if callable(method):
                try:
                    return self._call_with_supported_kwargs(method, {"agent": actor, "agent_name": actor})
                except TypeError:
                    continue
        return None

    def _select_default_action(self, action_space: Any) -> Any:
        if isinstance(action_space, dict):
            values = action_space.get("actions")
            if isinstance(values, list) and values:
                return values[0]
            for value in action_space.values():
                if isinstance(value, (list, tuple)) and value:
                    return value[0]
        if isinstance(action_space, (list, tuple)) and action_space:
            return action_space[0]
        return None

    def _reset_environment(self, env: Any, controlled_agent: str, seed: int | None) -> Any:
        reset_method = getattr(env, "reset", None)
        if not callable(reset_method):
            return None
        try:
            return self._call_without_gym_warnings(self._call_with_supported_kwargs, reset_method, {"agent": controlled_agent, "seed": seed})
        except TypeError:
            return self._call_without_gym_warnings(reset_method)

    def _step_environment(self, env: Any, controlled_agent: str, action: Any) -> Any:
        method = getattr(env, "step", None)
        if not callable(method):
            raise AdapterRuntimeError("Configured CybORG runtime does not expose a step() method.")
        return self._call_without_gym_warnings(self._call_with_supported_kwargs, method, {"agent": controlled_agent, "action": action})

    def _call_without_gym_warnings(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            warnings.filterwarnings("ignore", module=r"gym(\..*)?$")
            warnings.filterwarnings("ignore", message=r".*rng\.randint.*")
            return fn(*args, **kwargs)

    def _call_with_supported_kwargs(self, fn: Any, payload: dict[str, Any]) -> Any:
        params = signature(fn).parameters
        kwargs = {name: value for name, value in payload.items() if name in params and value is not None}
        if not kwargs and payload:
            raise TypeError("No compatible arguments found")
        return fn(**kwargs)

    def _extract_reward(self, step_result: Any, controlled_agent: str, config: dict[str, Any]) -> dict[str, float]:
        if isinstance(step_result, dict):
            reward = step_result.get("reward") or step_result.get("rewards")
            if isinstance(reward, dict):
                return {str(key).lower(): float(value) for key, value in reward.items()}
            if reward is not None:
                return self._map_single_reward(float(reward), controlled_agent, config)

        reward = getattr(step_result, "reward", None)
        if isinstance(reward, dict):
            return {str(key).lower(): float(value) for key, value in reward.items()}
        if reward is not None:
            return self._map_single_reward(float(reward), controlled_agent, config)
        return {"attacker": 0.0, "defender": 0.0}

    def _extract_observation(self, step_result: Any) -> Any:
        if hasattr(step_result, "observation"):
            return self._to_jsonable(getattr(step_result, "observation", None))
        if isinstance(step_result, dict):
            return self._to_jsonable(step_result.get("observation") or step_result.get("obs") or step_result)
        observation = getattr(step_result, "observation", None)
        if observation is None:
            observation = getattr(step_result, "obs", None)
        return self._to_jsonable(observation)

    def _estimate_belief(self, step_result: Any, runtime_state: dict) -> float:
        observation = self._extract_observation(step_result)
        if isinstance(observation, dict):
            for key in ("belief", "attacker_belief", "confidence"):
                value = observation.get(key)
                if isinstance(value, (int, float)):
                    return round(float(value), 4)
        previous = float(runtime_state.get("belief", 0.0))
        return round(min(1.0, previous + 0.05), 4)

    def _evaluate_real_outcome(
        self,
        observation: Any,
        phase_name: str,
        runtime_state: dict[str, Any],
        attacker_action: Any,
        defender_action: Any,
        raw_reward: dict[str, float],
    ) -> dict[str, Any]:
        success_state = self._extract_success_state(observation)
        defender_action_name = self._action_name(defender_action, "auto_defender")
        attacker_action_name = self._action_name(attacker_action, "auto_attacker")
        phase_key = str(phase_name).lower()
        attack_attempted = self._is_attack_attempt(phase_key, attacker_action_name)
        active_defense_bonus = {
            "RetakeControl": 0.4,
            "RemoveOtherSessions": 0.32,
            "Remove": 0.3,
            "Analyse": 0.16,
            "Misinform": 0.22,
            "DecoyApache": 0.2,
            "Restore": 0.1,
            "BlockTraffic": 0.12,
            "AllowTraffic": 0.05,
            "Sleep": 0.0,
        }.get(defender_action_name, 0.08)
        raw_attacker_reward = float(raw_reward.get("attacker", 0.0))
        raw_signal = max(-0.18, min(0.18, raw_attacker_reward / 100.0))
        previous_belief = float(runtime_state.get("belief", 0.42))

        if attack_attempted:
            if success_state == "true":
                attacker_payoff = 0.62 + raw_signal
                defender_payoff = -0.52 - raw_signal / 2
                belief = self._clamp(previous_belief + 0.08, 0.08, 0.92)
                signal = f"{phase_name}阶段攻击取得突破，蓝方动作 {defender_action_name} 未能及时遏制。"
                attack_success = True
            elif success_state == "false":
                attacker_payoff = -0.16 - active_defense_bonus * 0.35 + raw_signal / 2
                defender_payoff = 0.42 + active_defense_bonus * 0.55
                belief = self._clamp(previous_belief - 0.09 - active_defense_bonus * 0.08, 0.08, 0.92)
                signal = f"{phase_name}阶段攻击被压制，蓝方动作 {defender_action_name} 形成有效遏制。"
                attack_success = False
            else:
                attack_success = defender_action_name == "Sleep" and phase_key == "exploit"
                if attack_success:
                    attacker_payoff = 0.28 + raw_signal
                    defender_payoff = -0.1
                    belief = self._clamp(previous_belief + 0.04, 0.08, 0.92)
                    signal = f"{phase_name}阶段攻击仍在推进，蓝方动作 {defender_action_name} 未形成明确压制。"
                else:
                    attacker_payoff = 0.04 + raw_signal / 2
                    defender_payoff = 0.18 + active_defense_bonus * 0.35
                    belief = self._clamp(previous_belief - 0.03 - active_defense_bonus * 0.04, 0.08, 0.92)
                    signal = f"{phase_name}阶段攻击结果未定，蓝方动作 {defender_action_name} 正在收敛风险。"
        else:
            attack_success = False
            attacker_payoff = 0.02 + raw_signal / 3
            defender_payoff = 0.12 + active_defense_bonus * 0.28
            belief = self._clamp(previous_belief - 0.02 - active_defense_bonus * 0.03, 0.08, 0.92)
            signal = f"{phase_name}阶段蓝方执行 {defender_action_name}，为后续攻防做准备。"

        if attacker_action_name == "auto_attacker" and attack_attempted:
            attacker_payoff -= 0.04
            defender_payoff += 0.03

        return {
            "payoff": {
                "attacker": round(attacker_payoff, 4),
                "defender": round(defender_payoff, 4),
            },
            "belief": round(belief, 4),
            "signal": signal,
            "attackAttempted": attack_attempted,
            "attackSuccess": attack_success,
            "successState": success_state,
        }

    def _is_attack_attempt(self, phase_key: str, attacker_action_name: str) -> bool:
        action = attacker_action_name.lower()
        if any(keyword in action for keyword in ("exploit", "privilege", "impact", "escalate", "destroy")):
            return True
        if any(keyword in action for keyword in ("discover", "scan", "recon")):
            return False
        return phase_key in {"exploit", "impact", "attack"}

    def _extract_success_state(self, observation: Any) -> str:
        if not isinstance(observation, dict):
            return "unknown"
        success = observation.get("success")
        if success is None:
            return "unknown"
        success_text = str(success).lower()
        if "true" in success_text:
            return "true"
        if "false" in success_text:
            return "false"
        return "unknown"

    def _action_name(self, action: Any, default: str) -> str:
        if action is None:
            return default
        action_name = getattr(action, "__class__", type(action)).__name__
        if action_name in {"str", "NoneType"}:
            return self._stringify_action(action, default)
        return action_name

    def _extract_message(self, step_result: Any, phase: str) -> str:
        if isinstance(step_result, dict):
            for key in ("message", "info", "signal"):
                value = step_result.get(key)
                if value is not None:
                    return str(value)
        for attr in ("message", "info", "signal"):
            value = getattr(step_result, attr, None)
            if value is not None:
                return str(value)
        error_msg = getattr(step_result, "error_msg", None)
        if error_msg:
            return str(error_msg)
        return f"phase {phase} completed"

    def _stringify_action(self, action: Any, default: str) -> str:
        if action is None:
            return default
        action_str = str(action)
        if "InvalidAction" in action_str:
            return default
        return action_str

    def _to_jsonable(self, value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            return {str(key): self._to_jsonable(item) for key, item in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [self._to_jsonable(item) for item in value]
        return repr(value)

    def _describe_spec(self, spec: Any) -> str:
        if isinstance(spec, str):
            return spec
        if isinstance(spec, dict):
            return str(spec.get("path") or spec.get("class") or spec.get("module") or "unknown")
        return "unknown"

    def _describe_runtime(self, config: dict[str, Any]) -> str:
        if "scenario_generator" in config:
            generator = self._describe_spec(config["scenario_generator"])
            return f"CybORG({generator})"
        return self._describe_spec(config.get("environment"))

    def _get_controlled_agent(self, config: dict[str, Any]) -> str:
        return str(config.get("controlled_agent") or config.get("external_agent") or self._get_defender_agent(config))

    def _resolve_controlled_agent(self, env: Any, config: dict[str, Any]) -> str:
        configured = self._get_controlled_agent(config)
        active_agents = list(getattr(env, "active_agents", []) or [])
        if configured in active_agents:
            return configured

        preferred_prefixes = [
            self._get_defender_agent(config).lower(),
            "blue",
            self._get_attacker_agent(config).lower(),
            "red",
        ]
        for prefix in preferred_prefixes:
            for agent in active_agents:
                if str(agent).lower().startswith(prefix):
                    return str(agent)

        if active_agents:
            return str(active_agents[0])
        return configured

    def _get_attacker_agent(self, config: dict[str, Any]) -> str:
        return str(config.get("attacker_agent") or self.attacker_agent_name)

    def _get_defender_agent(self, config: dict[str, Any]) -> str:
        return str(config.get("defender_agent") or self.defender_agent_name)

    def _role_for_agent(self, config: dict[str, Any], agent_name: str) -> str:
        if agent_name == self._get_attacker_agent(config):
            return "attacker"
        if agent_name == self._get_defender_agent(config):
            return "defender"
        return agent_name.lower()

    def _safe_last_action(self, env: Any, agent_name: str) -> Any:
        getter = getattr(env, "get_last_action", None)
        if callable(getter):
            try:
                return getter(agent_name)
            except Exception:
                return None
        return None

    def _resolve_last_action(self, env: Any, config: dict[str, Any], role: str) -> Any:
        preferred_agent = self._get_attacker_agent(config) if role == "attacker" else self._get_defender_agent(config)
        preferred = self._safe_last_action(env, preferred_agent)
        if self._is_meaningful_action(preferred):
            return preferred

        active_agents = list(getattr(env, "active_agents", []) or [])
        prefixes = ["red"] if role == "attacker" else ["blue"]
        prefixes.append(str(preferred_agent).lower())
        for prefix in prefixes:
            for agent_name in active_agents:
                agent_str = str(agent_name)
                if not agent_str.lower().startswith(prefix):
                    continue
                action = self._safe_last_action(env, agent_str)
                if self._is_meaningful_action(action):
                    return action
        return preferred

    def _is_meaningful_action(self, action: Any) -> bool:
        if action is None:
            return False
        action_name = str(action)
        return "InvalidAction" not in action_name

    def _map_single_reward(self, reward: float, controlled_agent: str, config: dict[str, Any]) -> dict[str, float]:
        if controlled_agent == self._get_defender_agent(config):
            return {"attacker": -reward, "defender": reward}
        if controlled_agent == self._get_attacker_agent(config):
            return {"attacker": reward, "defender": -reward}
        return {"attacker": reward, "defender": 0.0}


def create_cyborg_adapter(mode: str) -> CyborgAdapter:
    normalized = mode.lower().strip()
    if normalized == "mock":
        return MockCyborgAdapter()

    real_adapter = RealCyborgAdapter()
    if normalized == "cyborg":
        return real_adapter
    if normalized == "auto":
        return real_adapter if real_adapter.is_available() else MockCyborgAdapter()
    raise AdapterConfigurationError(f"Unsupported simulation backend mode '{mode}'.")
