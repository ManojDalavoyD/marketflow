import json
from datetime import date
from typing import Any
from urllib.parse import unquote_plus

import boto3
import structlog
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.campaign import Campaign, CampaignStatusEnum
from app.models.ingestion import IngestedFile
from app.models.partner import Partner
from app.models.run import Run
from app.services.audit_service import log_audit_event
from app.services.run_service import create_run_from_bytes, execute_pipeline_for_run
from app.services.storage import StorageBackend, compute_sha256, get_storage_backend
from app.services.widget_service import get_effective_pipeline_for_partner

logger = structlog.get_logger(__name__)


def ingest_s3_object(
    db: Session,
    *,
    partner: Partner,
    bucket: str,
    key: str,
    campaign_code: str = "AUTO_WEEKLY",
    product_code: str = "DEFAULT",
    storage: StorageBackend | None = None,
) -> Run | None:
    """Ingest a single S3 object for a partner, enforcing SHA-256 duplicate protection."""
    if key.endswith("/"):
        return None
    file_name = key.rsplit("/", 1)[-1]
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else "csv"
    if ext not in {"csv", "xlsx"}:
        return None

    store = storage or get_storage_backend()
    raw_bytes = store.get_bytes(bucket, key)
    checksum = compute_sha256(raw_bytes)

    already_ingested = (
        db.query(IngestedFile)
        .filter(
            IngestedFile.partner_id == partner.id,
            IngestedFile.sha256_checksum == checksum,
        )
        .first()
    )
    if already_ingested is not None:
        log_audit_event(
            db,
            actor=None,
            action="DUPLICATE_FILE_SKIPPED",
            entity_type="ingested_file",
            entity_id=already_ingested.id,
            partner_id=partner.id,
            new_value={"file_name": file_name, "checksum": checksum, "source_path": key},
        )
        db.commit()
        return None

    active_pipe = get_effective_pipeline_for_partner(db, partner.id)
    resolved_campaign_code = campaign_code
    resolved_product_code = product_code
    resolved_campaign_id: int | None = None
    if campaign_code == "AUTO_WEEKLY":
        active_campaign = (
            db.query(Campaign)
            .filter(
                Campaign.partner_id == partner.id,
                Campaign.status == CampaignStatusEnum.ACTIVE,
            )
            .order_by(Campaign.id.desc())
            .first()
        )
        if active_campaign is not None:
            resolved_campaign_code = active_campaign.campaign_code
            resolved_product_code = active_campaign.product_code
            resolved_campaign_id = active_campaign.id

    run = create_run_from_bytes(
        db,
        partner_id=partner.id,
        campaign_code=resolved_campaign_code,
        product_code=resolved_product_code,
        file_name=file_name,
        file_format=ext,
        received_date=date.today(),
        raw_bytes=raw_bytes,
        actor=None,
        storage=store,
    )
    if resolved_campaign_id is not None and run.campaign_id is None:
        run.campaign_id = resolved_campaign_id
    if active_pipe is not None and run.pipeline_id is None:
        run.pipeline_id = active_pipe.id
    ingested = IngestedFile(
        partner_id=partner.id,
        file_name=file_name,
        sha256_checksum=checksum,
        source_type="s3",
        source_path=key,
        status="INGESTED",
        run_id=run.id,
    )
    db.add(ingested)
    db.commit()

    return execute_pipeline_for_run(db, run=run, actor=None, storage=store)


def poll_s3_landing_for_partner(
    db: Session,
    *,
    partner: Partner,
    campaign_code: str = "AUTO_WEEKLY",
    product_code: str = "DEFAULT",
    storage: StorageBackend | None = None,
) -> list[Run]:
    """Detect new files in partner's S3 landing prefix, guard against duplicates, and run."""
    store = storage or get_storage_backend()
    settings = get_settings()
    keys = store.list_keys(settings.s3_bucket_landing, prefix=partner.s3_landing_prefix)
    created_runs: list[Run] = []

    for key in keys:
        executed = ingest_s3_object(
            db,
            partner=partner,
            bucket=settings.s3_bucket_landing,
            key=key,
            campaign_code=campaign_code,
            product_code=product_code,
            storage=store,
        )
        if executed is not None:
            created_runs.append(executed)

    return created_runs


def poll_all_partners_landing(
    db: Session,
    *,
    storage: StorageBackend | None = None,
) -> list[Run]:
    """Poll S3 landing prefixes for all active partners."""
    partners = db.query(Partner).filter(Partner.is_active.is_(True)).all()
    all_runs: list[Run] = []
    for p in partners:
        all_runs.extend(poll_s3_landing_for_partner(db, partner=p, storage=storage))
    return all_runs


def consume_sqs_intake_events(
    db: Session,
    *,
    queue_url: str | None = None,
    max_messages: int = 10,
    wait_seconds: int = 2,
    sqs_client: Any = None,
    storage: StorageBackend | None = None,
) -> list[Run]:
    """Consume S3 ObjectCreated events from SQS and trigger automated pipeline runs."""
    settings = get_settings()
    target_queue = (queue_url if queue_url is not None else settings.sqs_intake_queue_url).strip()
    if not target_queue:
        return []

    sqs = sqs_client or boto3.client("sqs", region_name=settings.s3_region)
    resp = sqs.receive_message(
        QueueUrl=target_queue,
        MaxNumberOfMessages=max_messages,
        WaitTimeSeconds=wait_seconds,
    )
    messages = resp.get("Messages", [])
    if not messages:
        return []

    partners = db.query(Partner).filter(Partner.is_active.is_(True)).all()
    created_runs: list[Run] = []

    for msg in messages:
        receipt = msg.get("ReceiptHandle")
        try:
            body = json.loads(msg.get("Body", "{}"))
            records = body.get("Records", [])
            for rec in records:
                s3_info = rec.get("s3", {})
                bucket = s3_info.get("bucket", {}).get("name") or settings.s3_bucket_landing
                raw_key = s3_info.get("object", {}).get("key", "")
                key = unquote_plus(raw_key)
                if not key:
                    continue

                matched_partner = next(
                    (p for p in partners if key.startswith(p.s3_landing_prefix)),
                    None,
                )
                if matched_partner is None:
                    logger.warning("intake.sqs_unmatched_prefix", key=key)
                    continue

                executed = ingest_s3_object(
                    db,
                    partner=matched_partner,
                    bucket=bucket,
                    key=key,
                    storage=storage,
                )
                if executed is not None:
                    created_runs.append(executed)

            if receipt:
                sqs.delete_message(QueueUrl=target_queue, ReceiptHandle=receipt)
        except Exception as exc:
            logger.warning("intake.sqs_message_failed", error=str(exc))

    return created_runs
