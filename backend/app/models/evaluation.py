from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    strategy_model_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("strategy_models.id", ondelete="CASCADE"), nullable=False
    )
    scenario_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True
    )
    run_type: Mapped[str] = mapped_column(String(64), default="population_tournament", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    strategy_model = relationship("StrategyModel", back_populates="evaluation_runs")
    scenario = relationship("Scenario", back_populates="evaluation_runs")

    @property
    def model_name(self) -> str:
        if self.strategy_model is not None:
            return self.strategy_model.name
        return str(self.payload.get("modelName", ""))

    @property
    def scenario_name(self) -> str:
        if self.scenario is not None:
            return self.scenario.name
        return str(self.payload.get("scenarioName", ""))
