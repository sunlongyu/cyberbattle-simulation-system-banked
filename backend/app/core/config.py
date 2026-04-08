from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_host: str = "127.0.0.1"
    app_port: int = 8000
    database_url: str = "sqlite:///./dev.db"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8080"])
    simulation_backend: str = "auto"
    auto_seed_scenarios: bool = True
    reports_dir: str = str(Path("reports"))
    model_artifacts_dir: str = str(Path("artifacts/models"))
    generated_scenarios_dir: str = str(Path("generated/scenarios"))
    cyborg_source_path: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
