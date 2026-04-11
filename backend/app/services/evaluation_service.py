from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.evaluation import EvaluationRun
from app.models.strategy_model import StrategyModel


class EvaluationService:
    run_type = "population_tournament"

    def list_runs(self, db: Session) -> list[EvaluationRun]:
        return db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).all()

    def get(self, db: Session, run_id: str) -> EvaluationRun | None:
        return db.get(EvaluationRun, run_id)

    def get_overview(self, db: Session) -> dict:
        runs = self.list_runs(db)
        latest_run = runs[0] if runs else None
        return {
            "latestRunId": None if latest_run is None else latest_run.id,
            "counts": {
                "total": len(runs),
                "completed": sum(1 for run in runs if run.status == "completed"),
                "failed": sum(1 for run in runs if run.status == "failed"),
            },
            "runs": runs,
        }

    def create_population_tournament(self, db: Session, model: StrategyModel) -> EvaluationRun:
        artifact = self._load_artifact(model)
        policy_model = artifact.get("policyModel", {}) if isinstance(artifact, dict) else {}
        rollout_summary = policy_model.get("rolloutSummary", {}) if isinstance(policy_model, dict) else {}
        self_play = rollout_summary.get("selfPlay", {}) if isinstance(rollout_summary, dict) else {}
        population_snapshots = self_play.get("populationSnapshots", []) if isinstance(self_play, dict) else []
        evaluation_matrix = self_play.get("evaluationMatrix", {}) if isinstance(self_play, dict) else {}
        if not population_snapshots or not isinstance(evaluation_matrix, dict) or not evaluation_matrix.get("cells"):
            raise ValueError("Model artifact does not contain population snapshots and evaluation matrix.")

        schedule = self._build_tournament_schedule(evaluation_matrix)
        rankings = self._build_run_rankings(evaluation_matrix)
        historical_rankings = self._build_historical_rankings(db, model.id, rankings)
        payload = {
            "modelName": model.name,
            "scenarioName": model.scene,
            "sourcePolicyVersion": policy_model.get("version", ""),
            "sourcePolicyType": policy_model.get("type", ""),
            "populationSnapshots": population_snapshots,
            "evaluationMatrix": evaluation_matrix,
            "schedule": schedule,
            "rankings": rankings,
            "historicalRankings": historical_rankings,
        }
        run = EvaluationRun(
            strategy_model_id=model.id,
            scenario_id=model.scenario_id,
            run_type=self.run_type,
            status="completed",
            payload=payload,
            completed_at=datetime.now(timezone.utc),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    def _load_artifact(self, model: StrategyModel) -> dict:
        artifact_path = str(model.artifact_path or "").strip()
        if not artifact_path:
            raise ValueError("Model does not have a stored artifact.")
        candidate_paths = [Path(artifact_path)]
        if not candidate_paths[0].is_absolute():
            candidate_paths.append(Path("backend") / artifact_path)
        path = next((item for item in candidate_paths if item.exists()), None)
        if path is None:
            raise ValueError("Model artifact path does not exist.")
        return json.loads(path.read_text(encoding="utf-8"))

    def _build_tournament_schedule(self, evaluation_matrix: dict) -> list[dict]:
        cells = evaluation_matrix.get("cells", [])
        if not isinstance(cells, list):
            return []
        schedule: list[dict] = []
        round_index = 1
        for cell in cells:
            if not isinstance(cell, dict):
                continue
            defender_id = str(cell.get("defenderSnapshotId", ""))
            attacker_id = str(cell.get("attackerSnapshotId", ""))
            if not defender_id or not attacker_id or defender_id == attacker_id:
                continue
            schedule.append(
                {
                    "round": round_index,
                    "matchId": f"{defender_id}_vs_{attacker_id}",
                    "defenderSnapshotId": defender_id,
                    "attackerSnapshotId": attacker_id,
                    "expectedDefenderReward": float(cell.get("averageDefenderReward", 0.0) or 0.0),
                    "expectedAttackerReward": float(cell.get("averageAttackerReward", 0.0) or 0.0),
                    "expectedDefenseSuccessRate": float(cell.get("defenseSuccessRate", 0.0) or 0.0),
                    "expectedAttackSuccessRate": float(cell.get("attackSuccessRate", 0.0) or 0.0),
                }
            )
            round_index += 1
        return schedule

    def _build_run_rankings(self, evaluation_matrix: dict) -> list[dict]:
        cells = evaluation_matrix.get("cells", [])
        ranking_index: dict[str, dict] = {}
        for cell in cells:
            if not isinstance(cell, dict):
                continue
            defender_id = str(cell.get("defenderSnapshotId", ""))
            attacker_id = str(cell.get("attackerSnapshotId", ""))
            if defender_id:
                defender_stats = ranking_index.setdefault(
                    defender_id,
                    {
                        "snapshotId": defender_id,
                        "defenderScore": 0.0,
                        "attackerScore": 0.0,
                        "defenderMatches": 0,
                        "attackerMatches": 0,
                    },
                )
                defender_stats["defenderScore"] += float(cell.get("averageDefenderReward", 0.0) or 0.0) + float(
                    cell.get("defenseSuccessRate", 0.0) or 0.0
                )
                defender_stats["defenderMatches"] += 1
            if attacker_id:
                attacker_stats = ranking_index.setdefault(
                    attacker_id,
                    {
                        "snapshotId": attacker_id,
                        "defenderScore": 0.0,
                        "attackerScore": 0.0,
                        "defenderMatches": 0,
                        "attackerMatches": 0,
                    },
                )
                attacker_stats["attackerScore"] += float(cell.get("averageAttackerReward", 0.0) or 0.0) + float(
                    cell.get("attackSuccessRate", 0.0) or 0.0
                )
                attacker_stats["attackerMatches"] += 1

        rankings: list[dict] = []
        for snapshot_id, stats in ranking_index.items():
            defender_average = stats["defenderScore"] / max(stats["defenderMatches"], 1)
            attacker_average = stats["attackerScore"] / max(stats["attackerMatches"], 1)
            total_score = round((defender_average + attacker_average) / 2, 4)
            rankings.append(
                {
                    "snapshotId": snapshot_id,
                    "defenderScore": round(defender_average, 4),
                    "attackerScore": round(attacker_average, 4),
                    "totalScore": total_score,
                }
            )
        rankings.sort(key=lambda item: (item["totalScore"], item["defenderScore"], item["attackerScore"]), reverse=True)
        for index, item in enumerate(rankings, start=1):
            item["rank"] = index
        return rankings

    def _build_historical_rankings(self, db: Session, model_id: str, current_rankings: list[dict]) -> list[dict]:
        previous_runs = (
            db.query(EvaluationRun)
            .filter(EvaluationRun.strategy_model_id == model_id, EvaluationRun.run_type == self.run_type)
            .order_by(EvaluationRun.created_at.asc())
            .all()
        )
        historical_index: dict[str, dict] = {}
        for run in previous_runs:
            run_rankings = run.payload.get("rankings", []) if isinstance(run.payload, dict) else []
            for entry in run_rankings:
                if not isinstance(entry, dict):
                    continue
                snapshot_id = str(entry.get("snapshotId", ""))
                if not snapshot_id:
                    continue
                bucket = historical_index.setdefault(
                    snapshot_id,
                    {"snapshotId": snapshot_id, "appearances": 0, "scoreSum": 0.0, "bestRank": 10**9, "lastRank": None},
                )
                bucket["appearances"] += 1
                bucket["scoreSum"] += float(entry.get("totalScore", 0.0) or 0.0)
                bucket["bestRank"] = min(bucket["bestRank"], int(entry.get("rank", 10**9) or 10**9))
                bucket["lastRank"] = int(entry.get("rank", 0) or 0)

        for entry in current_rankings:
            snapshot_id = str(entry.get("snapshotId", ""))
            bucket = historical_index.setdefault(
                snapshot_id,
                {"snapshotId": snapshot_id, "appearances": 0, "scoreSum": 0.0, "bestRank": 10**9, "lastRank": None},
            )
            bucket["appearances"] += 1
            bucket["scoreSum"] += float(entry.get("totalScore", 0.0) or 0.0)
            bucket["bestRank"] = min(bucket["bestRank"], int(entry.get("rank", 10**9) or 10**9))
            bucket["lastRank"] = int(entry.get("rank", 0) or 0)

        historical_rankings = [
            {
                "snapshotId": snapshot_id,
                "appearances": data["appearances"],
                "averageScore": round(data["scoreSum"] / max(data["appearances"], 1), 4),
                "bestRank": None if data["bestRank"] == 10**9 else data["bestRank"],
                "lastRank": data["lastRank"],
            }
            for snapshot_id, data in historical_index.items()
        ]
        historical_rankings.sort(key=lambda item: (item["averageScore"], -(item["bestRank"] or 10**9)), reverse=True)
        return historical_rankings
