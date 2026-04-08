from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ScenarioTemplate:
    template_id: str
    name: str
    description: str
    payload: dict[str, Any]


_TEMPLATE_DIR = Path(__file__).resolve().parent


def list_scenario_templates() -> list[ScenarioTemplate]:
    templates: list[ScenarioTemplate] = []
    for path in sorted(_TEMPLATE_DIR.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        templates.append(
            ScenarioTemplate(
                template_id=path.stem,
                name=str(payload.get("name", path.stem)),
                description=str(payload.get("description", "")),
                payload=payload,
            )
        )
    return templates


def get_scenario_template(template_id: str) -> ScenarioTemplate | None:
    normalized = template_id.strip()
    for template in list_scenario_templates():
        if template.template_id == normalized:
            return template
    return None
