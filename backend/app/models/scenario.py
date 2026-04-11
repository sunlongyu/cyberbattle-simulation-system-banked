from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    topology: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    attacker_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    defense_assets: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    strategy_models = relationship("StrategyModel", back_populates="scenario")
    simulation_sessions = relationship("SimulationSession", back_populates="scenario")
    analysis_results = relationship("AnalysisResult", back_populates="scenario")
    evaluation_runs = relationship("EvaluationRun", back_populates="scenario")
