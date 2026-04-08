from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, text

from app.db.session import configure_database, ensure_schema_compatibility, normalize_database_url, summarize_database_url


def test_normalize_database_url_converts_postgresql_scheme() -> None:
    original = "postgresql://user:secret@example.com/dbname?sslmode=require"
    normalized = normalize_database_url(original)

    assert normalized.startswith("postgresql+psycopg://")


def test_summarize_database_url_masks_password() -> None:
    original = "postgresql://user:secret@example.com/dbname?sslmode=require"
    summary = summarize_database_url(original)

    assert "secret" not in summary
    assert "user:***@" in summary


def test_ensure_schema_compatibility_adds_runtime_columns_for_legacy_sqlite(tmp_path: Path) -> None:
    database_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{database_path}", future=True)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE strategy_models (
                    id VARCHAR(36) PRIMARY KEY,
                    name VARCHAR(200) NOT NULL,
                    version VARCHAR(64) NOT NULL,
                    status VARCHAR(32) NOT NULL,
                    scene VARCHAR(200) NOT NULL,
                    notes TEXT NOT NULL,
                    metrics JSON NOT NULL,
                    artifact_path VARCHAR(512) NOT NULL,
                    scenario_id VARCHAR(36),
                    last_trained_at DATETIME,
                    created_at DATETIME,
                    updated_at DATETIME
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE analysis_results (
                    id VARCHAR(36) PRIMARY KEY,
                    scenario_id VARCHAR(36) NOT NULL,
                    strategy_model_id VARCHAR(36),
                    metrics JSON NOT NULL,
                    report_path VARCHAR(512) NOT NULL,
                    completed_at DATETIME
                )
                """
            )
        )

    configure_database(f"sqlite:///{database_path}")
    applied = ensure_schema_compatibility()

    assert "strategy_models.runtime_config" in applied
    assert "analysis_results.simulation_session_id" in applied

    verification_engine = create_engine(f"sqlite:///{database_path}", future=True)
    with verification_engine.begin() as connection:
        strategy_columns = {row[1] for row in connection.execute(text("PRAGMA table_info('strategy_models')"))}
        result_columns = {row[1] for row in connection.execute(text("PRAGMA table_info('analysis_results')"))}

    assert "runtime_config" in strategy_columns
    assert "simulation_session_id" in result_columns
