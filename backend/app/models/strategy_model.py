from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class StrategyModel(Base):
    __tablename__ = "strategy_models"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="untrained", nullable=False)
    scene: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    runtime_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    scenario_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True
    )
    last_trained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    scenario = relationship("Scenario", back_populates="strategy_models")
    simulation_sessions = relationship("SimulationSession", back_populates="strategy_model")
    analysis_results = relationship("AnalysisResult", back_populates="strategy_model")
    evaluation_runs = relationship("EvaluationRun", back_populates="strategy_model", cascade="all, delete-orphan")
