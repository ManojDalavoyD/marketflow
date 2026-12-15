from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.run import RunStatusEnum, ToleranceStatusEnum


class RunStepMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step_name: str
    step_order: int
    in_count: int
    passed_count: int
    changed_count: int
    rejected_count: int
    tolerance_status: ToleranceStatusEnum
    tolerance_detail: str | None
    reason_counts: dict[str, int]
    completed_at: datetime


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    partner_id: int
    campaign_id: int | None = None
    campaign_code: str
    product_code: str
    file_name: str
    file_format: str
    received_date: date
    sha256_checksum: str
    status: RunStatusEnum
    current_step: str
    intake_rejection_reason: str | None
    review_comment: str | None
    total_in: int
    total_mailable: int
    total_rejected: int
    rule_set_id: int | None
    layout_id: int | None
    pipeline_id: int | None = None
    pipeline_name: str | None = None
    pipeline_nodes: list[dict[str, Any]] = Field(default_factory=list)
    has_seed_decoy_qa: bool = False
    suppress_existing_customers: bool = True
    suppress_prior_responders: bool = True
    job_suppression_list_id: int | None = None
    job_suppression_list_ids: list[int] = Field(default_factory=list)
    created_at: datetime
    completed_at: datetime | None
    step_metrics: list[RunStepMetricResponse] = Field(default_factory=list)


class RunReviewAction(BaseModel):
    action: str = Field(pattern=r"^(approve|reject)$")
    comment: str = Field(min_length=2, max_length=1000)


class RecordLineageResponse(BaseModel):
    id: int
    run_id: int
    partner_id: int
    source_row_id: int
    external_customer_id: str | None
    first_name: str | None
    last_name: str | None
    address_line_1: str | None
    dob: str | None
    city: str | None
    state: str | None
    zip5: str | None
    zip4: str | None
    dpv_status: str | None
    ncoa_updated: bool
    final_status: str
    reason_code: str | None
    reason_explanation: str | None = None
    propensity_score: float | None
    decile: int | None
    key_code: str | None
    step_trail: list[dict[str, Any]]
