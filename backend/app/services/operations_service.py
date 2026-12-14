from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.campaign import Campaign, CampaignMailedPool
from app.models.run import RecordLineage, Run, RunStatusEnum
from app.models.user import User
from app.models.widgets import IntakeCheck
from app.services.audit_service import log_audit_event
from app.services.storage import StorageBackend, get_storage_backend


def cleanup_expired_records(
    db: Session,
    *,
    actor: User | None = None,
    campaign_grace_days: int = 7,
    storage: StorageBackend | None = None,
) -> dict[str, int]:
    """Auto-delete expired staged IntakeCheck files and expired Campaigns (after grace period) from RDS."""
    settings = get_settings()
    store = storage or get_storage_backend()
    now = datetime.now(timezone.utc)

    expired_checks = (
        db.query(IntakeCheck)
        .filter(IntakeCheck.expires_at.is_not(None), IntakeCheck.expires_at < now)
        .all()
    )
    deleted_intake_checks = 0
    for chk in expired_checks:
        if chk.staged_storage_key and store.exists(settings.s3_bucket_raw, chk.staged_storage_key):
            try:
                store.delete_object(settings.s3_bucket_raw, chk.staged_storage_key)
            except Exception:
                pass
        db.delete(chk)
        deleted_intake_checks += 1

    cutoff_date = date.today() - timedelta(days=max(0, int(campaign_grace_days)))
    expired_campaigns = (
        db.query(Campaign)
        .filter(Campaign.end_date.is_not(None), Campaign.end_date < cutoff_date)
        .all()
    )
    deleted_campaigns = 0
    for camp in expired_campaigns:
        # Preserve historical Run audit rows by detaching campaign_id before deleting the expired Campaign
        db.query(Run).filter(Run.campaign_id == camp.id).update({"campaign_id": None})
        db.query(CampaignMailedPool).filter(CampaignMailedPool.campaign_id == camp.id).delete()
        db.delete(camp)
        deleted_campaigns += 1

    if deleted_intake_checks or deleted_campaigns:
        log_audit_event(
            db,
            actor=actor,
            action="EXPIRED_RECORDS_CLEANUP",
            entity_type="rds_cleanup",
            entity_id="auto",
            new_value={
                "deleted_intake_checks": deleted_intake_checks,
                "deleted_campaigns": deleted_campaigns,
                "campaign_grace_days": campaign_grace_days,
            },
        )
    db.commit()
    return {
        "deleted_intake_checks": deleted_intake_checks,
        "deleted_campaigns": deleted_campaigns,
    }


def execute_retention_purge(
    db: Session,
    *,
    actor: User | None,
    retention_days_override: int | None = None,
    storage: StorageBackend | None = None,
) -> dict[str, int]:
    """Delete expired raw S3 files and anonymise PII in RecordLineage while keeping aggregate counts."""
    settings = get_settings()
    days = retention_days_override if retention_days_override is not None else settings.data_retention_days
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    store = storage or get_storage_backend()

    expired_runs = db.query(Run).filter(Run.created_at < cutoff).all()
    purged_runs = 0
    purged_lineage = 0

    for run in expired_runs:
        if run.raw_storage_key and store.exists(settings.s3_bucket_raw, run.raw_storage_key):
            store.delete_object(settings.s3_bucket_raw, run.raw_storage_key)
        updated = (
            db.query(RecordLineage)
            .filter(RecordLineage.run_id == run.id)
            .update(
                {
                    "encrypted_first_name": None,
                    "encrypted_last_name": None,
                    "encrypted_address_1": None,
                    "encrypted_dob": None,
                }
            )
        )
        purged_lineage += updated
        purged_runs += 1

    log_audit_event(
        db,
        actor=actor,
        action="AUDIT_PURGE_EXECUTED",
        entity_type="retention_policy",
        entity_id=f"days_{days}",
        new_value={"purged_runs": purged_runs, "purged_lineage_rows": purged_lineage},
    )
    db.commit()
    return {"purged_runs": purged_runs, "purged_lineage_rows": purged_lineage}


def get_operational_metrics(
    db: Session,
    *,
    allowed_partner_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Return run counts by status and total records processed, scoped by partner access."""
    status_query = db.query(Run.status, func.count(Run.id))
    totals_query = db.query(
        func.coalesce(func.sum(Run.total_in), 0),
        func.coalesce(func.sum(Run.total_mailable), 0),
        func.coalesce(func.sum(Run.total_rejected), 0),
    )
    if allowed_partner_ids is not None:
        status_query = status_query.filter(Run.partner_id.in_(allowed_partner_ids))
        totals_query = totals_query.filter(Run.partner_id.in_(allowed_partner_ids))

    status_rows = status_query.group_by(Run.status).all()
    runs_by_status = {
        (s.value if isinstance(s, RunStatusEnum) else str(s)): int(cnt)
        for s, cnt in status_rows
    }
    totals = totals_query.first()

    return {
        "runs_by_status": runs_by_status,
        "total_records_in": int(totals[0]) if totals else 0,
        "total_records_mailable": int(totals[1]) if totals else 0,
        "total_records_rejected": int(totals[2]) if totals else 0,
    }
