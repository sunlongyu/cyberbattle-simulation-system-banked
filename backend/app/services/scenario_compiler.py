from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
from typing import Any

import yaml

from app.core.config import settings


class ScenarioCompiler:
    base_template_relative_path = "CybORG/Simulator/Scenarios/scenario_files/Scenario2.yaml"

    zone_to_subnet = {
        "core": "Enterprise",
        "dmz": "Enterprise",
        "enterprise": "Enterprise",
        "office": "Enterprise",
        "business": "Enterprise",
        "field": "Operational",
        "operational": "Operational",
        "ot": "Operational",
        "ics": "Operational",
        "plant": "Operational",
        "user": "User",
        "access": "User",
    }

    def compile(
        self,
        scenario_id: str,
        name: str,
        topology: dict[str, Any],
        parameters: dict[str, Any],
        attacker_config: dict[str, Any],
        defense_assets: list[Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        nodes = list((topology or {}).get("nodes", []) or [])
        links = list((topology or {}).get("links", []) or [])
        if not nodes:
            return parameters, {}

        source_root = Path(str(settings.cyborg_source_path or "")).expanduser()
        if not source_root:
            raise ValueError("CYBORG_SOURCE_PATH is required to compile topology into an executable scenario.")

        base_template_path = self._resolve_base_template_path(source_root)
        if not base_template_path.exists():
            raise ValueError(f"Base CybORG scenario file not found at '{base_template_path}'.")

        base_data = yaml.load(base_template_path.read_text(encoding="utf-8"), Loader=yaml.FullLoader)
        compiled_yaml, compiled_mapping = self._build_compiled_yaml(base_data, nodes, links, attacker_config)

        output_dir = Path(settings.generated_scenarios_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{scenario_id}.yaml"
        output_path.write_text(yaml.safe_dump(compiled_yaml, sort_keys=False, allow_unicode=True), encoding="utf-8")

        compiled_parameters = dict(parameters or {})
        compiled_parameters["cyborg"] = {
            "scenario_generator": {
                "path": "CybORG.Simulator.Scenarios:FileReaderScenarioGenerator",
                "kwargs": {
                    "file_path": str(output_path.resolve()),
                },
            },
            "environment": "sim",
            "seed": int(compiled_parameters.get("seed", 7) or 7),
            "controlled_agent": "Blue",
            "attacker_agent": "Red",
            "defender_agent": "Blue",
            "agents": {
                "Red": {
                    "path": "CybORG.Agents:RedMeanderAgent",
                    "kwargs": {},
                }
            },
            "phases": ["recon", "exploit", "impact", "recovery"],
        }
        compiled_parameters["compiledTopology"] = {
            "engine": "cyborg-scenario2-compiler",
            "sourceScenario": str(base_template_path),
            "compiledScenarioPath": str(output_path.resolve()),
            "nodeCount": len(nodes),
            "linkCount": len(links),
            "defenseAssetCount": len(defense_assets or []),
            **compiled_mapping,
        }
        return compiled_parameters, {"compiledScenarioPath": str(output_path.resolve())}

    def _resolve_base_template_path(self, source_root: Path) -> Path:
        candidates = [
            source_root / self.base_template_relative_path,
            source_root / "Simulator/Scenarios/scenario_files/Scenario2.yaml",
            source_root / "CybORG/Simulator/Scenarios/scenario_files/Scenario2.yaml",
            source_root / "CybORG/CybORG/Simulator/Scenarios/scenario_files/Scenario2.yaml",
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0]

    def cleanup(self, parameters: dict[str, Any]) -> None:
        compiled_path = (
            (parameters or {}).get("compiledTopology", {}).get("compiledScenarioPath")
            or (parameters or {}).get("cyborg", {}).get("scenario_generator", {}).get("kwargs", {}).get("file_path")
        )
        if not compiled_path:
            return
        path = Path(compiled_path)
        generated_root = Path(settings.generated_scenarios_dir).resolve()
        try:
            resolved = path.resolve()
        except FileNotFoundError:
            return
        if generated_root in resolved.parents and resolved.exists():
            resolved.unlink()

    def _build_compiled_yaml(
        self,
        base_data: dict[str, Any],
        nodes: list[dict[str, Any]],
        links: list[dict[str, Any]],
        attacker_config: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        data = deepcopy(base_data)
        named_nodes = self._normalize_nodes(nodes)
        if not any(node["hostname"] == "Defender" for node in named_nodes):
            named_nodes.insert(
                0,
                {
                    "id": "__defender__",
                    "label": "Defender",
                    "type": "defender",
                    "zone": "core",
                    "hostname": "Defender",
                },
            )

        hosts: dict[str, Any] = {}
        subnets: dict[str, dict[str, Any]] = {}
        node_lookup: dict[str, dict[str, Any]] = {}

        for node in named_nodes:
            hostname = node["hostname"]
            if hostname == "Defender":
                hosts[hostname] = {"AWS_Info": [], "image": "Velociraptor_Server"}
                self._ensure_subnet(subnets, "Enterprise")
                node["subnet"] = "Enterprise"
                subnets["Enterprise"]["Hosts"].append(hostname)
                node_lookup[node["id"]] = node
                continue

            subnet_name = self._infer_subnet(node)
            self._ensure_subnet(subnets, subnet_name)
            host_image = self._image_for_node(node)
            host_info: dict[str, Any] = {"Interfaces": "All"}
            if host_image == "OP_Server":
                host_info["Services"] = ["OTService"]

            host_entry: dict[str, Any] = {
                "AWS_Info": [],
                "image": host_image,
                "info": {hostname: host_info},
            }
            confidentiality, availability = self._values_for_node(node)
            if confidentiality is not None:
                host_entry["ConfidentialityValue"] = confidentiality
            if availability is not None:
                host_entry["AvailabilityValue"] = availability

            hosts[hostname] = host_entry
            node["subnet"] = subnet_name
            subnets[subnet_name]["Hosts"].append(hostname)
            node_lookup[node["id"]] = node

        link_mappings, host_connectivity, service_exposure = self._apply_link_semantics(subnets, node_lookup, links)
        for subnet_name, subnet in subnets.items():
            subnet["Size"] = max(1, len(subnet["Hosts"]))

        blue_agent = data["Agents"]["Blue"]
        green_agent = data["Agents"]["Green"]
        red_agent = data["Agents"]["Red"]

        visible_hosts = list(hosts.keys())
        blue_agent["INT"]["Hosts"] = {host: {"Interfaces": "All", "System info": "All", "User info": "All"} for host in visible_hosts}
        green_agent["INT"]["Hosts"] = {host: {"Interfaces": "All", "System info": "All", "User info": "All"} for host in visible_hosts}
        red_agent["INT"]["Hosts"] = {}

        blue_agent["starting_sessions"] = self._build_blue_sessions(hosts)
        green_agent["starting_sessions"] = self._build_green_sessions(hosts)

        foothold_host = self._select_red_entry_host(node_lookup, hosts, attacker_config)
        red_agent["INT"]["Hosts"] = {foothold_host: {"Interfaces": "All", "System info": "All", "User info": "All"}}
        red_agent["starting_sessions"] = [
            {
                "hostname": foothold_host,
                "name": "RedEntry",
                "type": "RedAbstractSession",
                "username": self._red_username_for_host(hosts[foothold_host]),
            }
        ]

        data["Hosts"] = hosts
        data["Subnets"] = subnets
        data["Agents"]["Blue"] = blue_agent
        data["Agents"]["Green"] = green_agent
        data["Agents"]["Red"] = red_agent
        return data, {
            "nodeMappings": [
                {
                    "sourceNodeId": node["id"],
                    "sourceLabel": node["label"],
                    "sourceType": node["type"],
                    "sourceZone": node["zone"],
                    "compiledHostname": node["hostname"],
                    "compiledSubnet": node["subnet"],
                    "compiledImage": hosts[node["hostname"]]["image"] if node["hostname"] in hosts else "Velociraptor_Server",
                }
                for node in named_nodes
            ],
            "linkMappings": link_mappings,
            "hostConnectivity": host_connectivity,
            "serviceExposure": service_exposure,
            "subnetMappings": [
                {
                    "subnet": subnet_name,
                    "hosts": list(subnet["Hosts"]),
                    "connectedSubnets": sorted(
                        connection
                        for connection in subnet["NACLs"].keys()
                        if connection != "all"
                    ),
                }
                for subnet_name, subnet in subnets.items()
            ],
        }

    def _ensure_subnet(self, subnets: dict[str, dict[str, Any]], subnet_name: str) -> None:
        if subnet_name not in subnets:
            subnets[subnet_name] = {"Hosts": [], "NACLs": {}, "Size": 1}

    def _apply_link_semantics(
        self,
        subnets: dict[str, dict[str, Any]],
        node_lookup: dict[str, dict[str, Any]],
        links: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        adjacency: dict[str, set[str]] = {subnet: set() for subnet in subnets}
        for subnet_name in subnets:
            adjacency[subnet_name].add(subnet_name)

        link_mappings: list[dict[str, Any]] = []
        host_connectivity: list[dict[str, Any]] = []
        service_exposure: list[dict[str, Any]] = []
        for link in links:
            source = node_lookup.get(str(link.get("from")))
            target = node_lookup.get(str(link.get("to")))
            if source is None or target is None:
                continue
            source_subnet = str(source["subnet"])
            target_subnet = str(target["subnet"])
            link_type = str(link.get("type") or "normal")
            profile = self._link_profile(link_type)
            if source_subnet != target_subnet:
                adjacency[source_subnet].add(target_subnet)
                adjacency[target_subnet].add(source_subnet)
            link_mappings.append(
                {
                    "sourceLinkId": str(link.get("id") or f"{link.get('from')}->{link.get('to')}"),
                    "fromNodeId": str(link.get("from")),
                    "toNodeId": str(link.get("to")),
                    "fromHostname": source["hostname"],
                    "toHostname": target["hostname"],
                    "fromSubnet": source_subnet,
                    "toSubnet": target_subnet,
                    "linkType": link_type,
                    "direction": profile["direction"],
                    "trustLevel": profile["trustLevel"],
                    "allowedServices": list(profile["allowedServices"]),
                    "allowedActions": list(profile["allowedActions"]),
                }
            )
            base_connectivity = {
                "sourceNodeId": str(link.get("from")),
                "targetNodeId": str(link.get("to")),
                "sourceHostname": source["hostname"],
                "targetHostname": target["hostname"],
                "direction": profile["direction"],
                "trustLevel": profile["trustLevel"],
                "allowedServices": list(profile["allowedServices"]),
                "allowedActions": list(profile["allowedActions"]),
            }
            host_connectivity.append(base_connectivity)
            service_exposure.append(
                {
                    "nodeId": str(link.get("from")),
                    "hostname": source["hostname"],
                    "exposedToNodeId": str(link.get("to")),
                    "exposedToHostname": target["hostname"],
                    "services": list(profile["allowedServices"]),
                    "trustLevel": profile["trustLevel"],
                }
            )
            if profile["direction"] == "bidirectional":
                host_connectivity.append(
                    {
                        **base_connectivity,
                        "sourceNodeId": str(link.get("to")),
                        "targetNodeId": str(link.get("from")),
                        "sourceHostname": target["hostname"],
                        "targetHostname": source["hostname"],
                    }
                )
                service_exposure.append(
                    {
                        "nodeId": str(link.get("to")),
                        "hostname": target["hostname"],
                        "exposedToNodeId": str(link.get("from")),
                        "exposedToHostname": source["hostname"],
                        "services": list(profile["allowedServices"]),
                        "trustLevel": profile["trustLevel"],
                    }
                )

        for subnet_name, connected_subnets in adjacency.items():
            nacls: dict[str, Any] = {}
            for connected_subnet in sorted(connected_subnets):
                if connected_subnet == subnet_name:
                    continue
                nacls[connected_subnet] = {"in": "all", "out": "all"}
            if not nacls:
                nacls["all"] = {"in": "all", "out": "all"}
            subnets[subnet_name]["NACLs"] = nacls

        return link_mappings, host_connectivity, service_exposure

    def _link_profile(self, link_type: str) -> dict[str, Any]:
        normalized = str(link_type).lower()
        if normalized in {"industrial", "control"}:
            return {
                "direction": "bidirectional",
                "trustLevel": "high",
                "allowedServices": ["OTService", "Modbus", "Telemetry"],
                "allowedActions": ["observe", "control", "respond"],
            }
        if normalized in {"management", "admin"}:
            return {
                "direction": "bidirectional",
                "trustLevel": "medium",
                "allowedServices": ["SSH", "RDP", "Telemetry"],
                "allowedActions": ["admin", "monitor", "respond"],
            }
        if normalized in {"sensor", "telemetry"}:
            return {
                "direction": "source_to_target",
                "trustLevel": "medium",
                "allowedServices": ["Telemetry"],
                "allowedActions": ["observe"],
            }
        return {
            "direction": "bidirectional",
            "trustLevel": "medium",
            "allowedServices": ["HTTP", "SMB", "Telemetry"],
            "allowedActions": ["observe", "lateral_move"],
        }

    def _normalize_nodes(self, nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        normalized: list[dict[str, Any]] = []
        for index, node in enumerate(nodes, start=1):
            raw_id = str(node.get("id") or f"node-{index}")
            label = str(node.get("label") or raw_id)
            preferred_name = self._sanitize_hostname(raw_id)
            if preferred_name in {"node", "host"}:
                preferred_name = self._sanitize_hostname(label or raw_id)
            hostname = self._unique_hostname(preferred_name, seen, fallback=f"Host_{index}")
            normalized.append(
                {
                    "id": raw_id,
                    "label": label,
                    "type": str(node.get("type") or "host"),
                    "zone": str(node.get("zone") or "user"),
                    "hostname": hostname,
                }
            )
        return normalized

    def _sanitize_hostname(self, value: str) -> str:
        sanitized = re.sub(r"[^A-Za-z0-9_]", "_", value.strip())
        sanitized = re.sub(r"_+", "_", sanitized).strip("_")
        if not sanitized:
            return "Host"
        if sanitized[0].isdigit():
            sanitized = f"H_{sanitized}"
        return sanitized[:48]

    def _unique_hostname(self, candidate: str, seen: set[str], fallback: str) -> str:
        name = candidate or fallback
        suffix = 1
        unique = name
        while unique in seen or unique in {"Blue", "Green", "Red"}:
            suffix += 1
            unique = f"{name}_{suffix}"
        seen.add(unique)
        return unique

    def _infer_subnet(self, node: dict[str, Any]) -> str:
        zone = str(node.get("zone", "user")).lower()
        node_type = str(node.get("type", "host")).lower()
        if node_type in {"honeypot", "decoy", "control-center", "scada", "gateway", "switch", "firewall"}:
            return "Enterprise"
        if node_type in {"rtu", "plc", "ics", "iot", "sensor"}:
            return "Operational"
        return self.zone_to_subnet.get(zone, "User")

    def _image_for_node(self, node: dict[str, Any]) -> str:
        node_type = str(node.get("type", "host")).lower()
        if node_type in {"honeypot", "decoy"}:
            return "linux_decoy_host"
        if node_type in {"control-center", "scada", "server", "op-server"}:
            return "OP_Server"
        if node_type in {"gateway", "switch", "router", "firewall", "rtu", "plc", "ics", "iot", "sensor"}:
            return "Gateway"
        if node_type in {"workstation", "windows", "client", "user"}:
            return "windows_user_host1"
        return "linux_user_host1"

    def _values_for_node(self, node: dict[str, Any]) -> tuple[str | None, str | None]:
        node_type = str(node.get("type", "host")).lower()
        if node_type in {"control-center", "scada", "server", "op-server"}:
            return "High", "High"
        if node_type in {"rtu", "plc", "ics"}:
            return "Medium", "High"
        if node_type in {"honeypot", "decoy"}:
            return "Low", "Low"
        if node_type in {"gateway", "switch", "router", "firewall"}:
            return "Medium", "Medium"
        return "None", "None"

    def _build_blue_sessions(self, hosts: dict[str, Any]) -> list[dict[str, Any]]:
        sessions: list[dict[str, Any]] = []
        for hostname, host in hosts.items():
            if hostname == "Defender":
                continue
            sessions.append(
                {
                    "hostname": hostname,
                    "name": f"Velo_{hostname}",
                    "parent": "VeloServer",
                    "type": "VelociraptorClient",
                    "username": self._blue_username_for_host(host),
                }
            )
        sessions.append(
            {
                "hostname": "Defender",
                "name": "VeloServer",
                "num_children_sessions": len(sessions),
                "type": "VelociraptorServer",
                "username": "ubuntu",
                "artifacts": ["NetworkConnections", "ProcessCreation"],
            }
        )
        return sessions

    def _build_green_sessions(self, hosts: dict[str, Any]) -> list[dict[str, Any]]:
        sessions: list[dict[str, Any]] = []
        for hostname in hosts:
            if hostname == "Defender":
                continue
            sessions.append(
                {
                    "hostname": hostname,
                    "name": "GreenSession",
                    "type": "green_session",
                    "username": "GreenAgent",
                }
            )
        return sessions

    def _select_red_entry_host(self, node_lookup: dict[str, dict[str, Any]], hosts: dict[str, Any], attacker_config: dict[str, Any]) -> str:
        preferred_id = str(attacker_config.get("entryNodeId") or attacker_config.get("sourceNodeId") or "").strip()
        if preferred_id and preferred_id in node_lookup:
            return node_lookup[preferred_id]["hostname"]
        for hostname, host in hosts.items():
            if hostname == "Defender":
                continue
            image = str(host.get("image", "")).lower()
            if "windows" in image:
                return hostname
        for hostname in hosts:
            if hostname != "Defender":
                return hostname
        return "Defender"

    def _blue_username_for_host(self, host: dict[str, Any]) -> str:
        image = str(host.get("image", "")).lower()
        if "windows" in image:
            return "SYSTEM"
        return "ubuntu"

    def _red_username_for_host(self, host: dict[str, Any]) -> str:
        image = str(host.get("image", "")).lower()
        if "windows" in image:
            return "SYSTEM"
        return "root"
