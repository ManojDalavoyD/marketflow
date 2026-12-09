from datetime import date

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ingestion import IngestedFile
from app.models.partner import Partner
from app.models.run import Run
from app.services.audit_service import log_audit_event
from app.services.run_service import create_run_from_bytes, execute_pipeline_for_run
from app.services.storage import StorageBackend, compute_sha256, get_storage_backend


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
        if key.endswith("/"):
            continue
        file_name = key.rsplit("/", 1)[-1]
        ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else "csv"
        if ext not in {"csv", "xlsx"}:
            continue

        raw_bytes = store.get_bytes(settings.s3_bucket_landing, key)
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
            continue

        run = create_run_from_bytes(
            db,
            partner_id=partner.id,
            campaign_code=campaign_code,
            product_code=product_code,
            file_name=file_name,
            file_format=ext,
            received_date=date.today(),
            raw_bytes=raw_bytes,
            actor=None,
            storage=store,
        )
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

        executed = execute_pipeline_for_run(db, run=run, actor=None, storage=store)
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
