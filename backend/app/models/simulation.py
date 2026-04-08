from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SimulationSession(Base):
    __tablename__ = "simulation_sessions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    scenario_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False
    )
    strategy_model_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("strategy_models.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="idle", nullable=False)
    current_round: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    phase: Mapped[str] = mapped_column(String(64), default="probe", nullable=False)
    runtime_state: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    scenario = relationship("Scenario", back_populates="simulation_sessions")
    strategy_model = relationship("StrategyModel", back_populates="simulation_sessions")
    events = relationship("SimulationEvent", back_populates="simulation_session", cascade="all, delete-orphan")

    @property
    def scenario_name(self) -> str:
        if self.scenario is not None:
            return self.scenario.name
        return str(self.runtime_state.get("scenario", {}).get("name", ""))

    @property
    def model_name(self) -> str:
        if self.strategy_model is not None:
            return self.strategy_model.name
        return str(self.runtime_state.get("model", {}).get("name", ""))


class SimulationEvent(Base):
    __tablename__ = "simulation_events"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    simulation_session_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("simulation_sessions.id", ondelete="CASCADE"), nullable=False
    )
    round_index: Mapped[int] = mapped_column(Integer, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    level: Mapped[str] = mapped_column(String(32), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    simulation_session = relationship("SimulationSession", back_populates="events")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    simulation_session_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("simulation_sessions.id", ondelete="SET NULL"), nullable=True
    )
    scenario_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False
    )
    strategy_model_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("strategy_models.id", ondelete="SET NULL"), nullable=True
    )
    metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    report_path: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    scenario = relationship("Scenario", back_populates="analysis_results")
    strategy_model = relationship("StrategyModel", back_populates="analysis_results")
    simulation_session = relationship("SimulationSession")

    @property
    def scenario_name(self) -> str:
        if self.scenario is not None:
            return self.scenario.name
        if self.simulation_session is not None:
            return self.simulation_session.scenario_name
        return ""

    @property
    def model_name(self) -> str:
        if self.strategy_model is not None:
            return self.strategy_model.name
        if self.simulation_session is not None:
            return self.simulation_session.model_name
        return ""
