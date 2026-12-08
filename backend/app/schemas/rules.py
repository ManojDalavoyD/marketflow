from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.rules import RuleSetStatusEnum


class ToleranceRuleInput(BaseModel):
    step_name: str = Field(min_length=1, max_length=64)
    metric_name: str = Field(min_length=1, max_length=64)
    warn_pct: float = Field(ge=0.0, le=100.0)
    stop_pct: float = Field(ge=0.0, le=100.0)

    @model_validator(mode="after")
    def validate_thresholds(self) -> "ToleranceRuleInput":
        if self.stop_pct < self.warn_pct:
            raise ValueError("stop_pct must be >= warn_pct")
        return self


class ToleranceRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    step_name: str
    metric_name: str
    warn_pct: float
    stop_pct: float


class RuleSetCreate(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    partner_id: int | None = None
    effective_from: date
    effective_to: date | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    tolerances: list[ToleranceRuleInput] = Field(default_factory=list)
    submit_for_approval: bool = True


class RuleSetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    name: str
    partner_id: int | None
    effective_from: date
    effective_to: date | None
    status: RuleSetStatusEnum
    config: dict[str, Any]
    created_at: datetime
    tolerances: list[ToleranceRuleResponse]
