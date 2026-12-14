from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.campaign import CampaignStatusEnum


class CampaignCreate(BaseModel):
    campaign_code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=128)
    partner_id: int | None = None
    product_code: str = Field(min_length=2, max_length=64)
    offer_code: str | None = Field(default=None, max_length=64)
    spoken_key: str | None = Field(default=None, max_length=64)
    start_date: date | None = None
    end_date: date | None = None
    target_mail_volume: int | None = Field(default=None, ge=1)
    budget_usd: float | None = Field(default=None, ge=0.0)
    cost_per_piece_usd: float = Field(default=0.65, ge=0.01)
    control_holdout_pct: float = Field(default=0.0, ge=0.0, le=50.0)
    allowed_states: list[str] = Field(default_factory=list)


class CampaignStatusUpdate(BaseModel):
    status: CampaignStatusEnum


class CampaignResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    campaign_code: str
    name: str
    partner_id: int | None
    product_code: str
    offer_code: str | None = None
    spoken_key: str | None = None
    start_date: date | None
    end_date: date | None
    target_mail_volume: int | None
    budget_usd: float | None
    cost_per_piece_usd: float
    control_holdout_pct: float
    allowed_states: list[str] = Field(default_factory=list)
    status: CampaignStatusEnum
    created_at: datetime
    run_count: int = 0
    mailed_count: int = 0
    remaining_volume: int | None = None
    estimated_spend_usd: float = 0.0
