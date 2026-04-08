from collections.abc import Generator
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = None
SessionLocal = None


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url


def _engine_kwargs_for_url(database_url: str) -> dict:
    engine_kwargs = {"future": True, "pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    else:
        engine_kwargs["pool_recycle"] = 300
    return engine_kwargs


def configure_database(database_url: str) -> None:
    global engine, SessionLocal
    normalized_url = normalize_database_url(database_url)
    engine = create_engine(normalized_url, **_engine_kwargs_for_url(normalized_url))
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


configure_database(settings.database_url)


def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("Database session factory is not configured.")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> dict[str, str]:
    if engine is None:
        return {"status": "error", "detail": "Database engine is not configured."}

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "detail": "Database connection succeeded.",
            "driver": engine.dialect.name,
        }
    except Exception as exc:
        return {
            "status": "error",
            "detail": str(exc),
            "driver": engine.dialect.name,
        }


def _table_has_column(inspector, table_name: str, column_name: str) -> bool:
    try:
        columns = inspector.get_columns(table_name)
    except Exception:
        return False
    return any(column.get("name") == column_name for column in columns)


def ensure_schema_compatibility() -> list[str]:
    if engine is None:
        return []

    inspector = inspect(engine)
    dialect = engine.dialect.name
    statements: list[tuple[str, str, str]] = []

    if _table_has_column(inspector, "strategy_models", "id") and not _table_has_column(inspector, "strategy_models", "runtime_config"):
        if dialect == "postgresql":
            statements.append(
                (
                    "strategy_models",
                    "runtime_config",
                    "ALTER TABLE strategy_models ADD COLUMN runtime_config JSON NOT NULL DEFAULT '{}'::json",
                )
            )
        else:
            statements.append(
                (
                    "strategy_models",
                    "runtime_config",
                    "ALTER TABLE strategy_models ADD COLUMN runtime_config JSON NOT NULL DEFAULT '{}'",
                )
            )

    if _table_has_column(inspector, "analysis_results", "id") and not _table_has_column(inspector, "analysis_results", "simulation_session_id"):
        statements.append(
            (
                "analysis_results",
                "simulation_session_id",
                "ALTER TABLE analysis_results ADD COLUMN simulation_session_id VARCHAR(36)",
            )
        )

    if not statements:
        return []

    applied: list[str] = []
    with engine.begin() as connection:
        for table_name, column_name, statement in statements:
            connection.execute(text(statement))
            applied.append(f"{table_name}.{column_name}")
    return applied


def summarize_database_url(database_url: str) -> str:
    database_url = normalize_database_url(database_url)
    if database_url.startswith("sqlite"):
        return database_url

    split = urlsplit(database_url)
    netloc = split.netloc
    if "@" in netloc:
        credentials, host = netloc.split("@", 1)
        username = credentials.split(":", 1)[0]
        netloc = f"{username}:***@{host}"
    return urlunsplit((split.scheme, netloc, split.path, split.query, split.fragment))
