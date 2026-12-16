from celery.schedules import crontab

from celery import Celery

from app.core.config import get_settings
from app.db.session import SessionLocal

settings = get_settings()

celery_app = Celery(
    "marketflow",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "consume-sqs-s3-intake": {
            "task": "app.worker.consume_sqs_intake_task",
            "schedule": crontab(minute="*"),
        },
        "poll-partner-s3-landing": {
            "task": "app.worker.poll_landing_buckets_task",
            "schedule": crontab(minute="*/15"),
        },
        "daily-retention-purge": {
            "task": "app.worker.run_retention_purge_task",
            "schedule": crontab(hour=2, minute=0),
        },
        "hourly-expired-cleanup": {
            "task": "app.worker.run_expired_cleanup_task",
            "schedule": crontab(minute=0),
        },
    },
)


@celery_app.task(name="app.worker.execute_run_task")
def execute_run_task(run_id: int, override_stop: bool = False) -> dict[str, str | int]:
    from app.models.run import Run, RunStatusEnum
    from app.services.run_service import execute_pipeline_for_run

    db = SessionLocal()
    try:
        run = db.query(Run).filter(Run.id == run_id).first()
        if run is None:
            return {"status": "not_found", "run_id": run_id}
        run.status = RunStatusEnum.RUNNING
        db.commit()
        db.refresh(run)
        result = execute_pipeline_for_run(db, run=run, actor=None, override_stop=override_stop)
        return {"run_id": result.id, "status": result.status.value}
    except Exception as exc:
        db.rollback()
        r_err = db.query(Run).filter(Run.id == run_id).first()
        if r_err is not None and r_err.status in (RunStatusEnum.QUEUED, RunStatusEnum.RUNNING):
            r_err.status = RunStatusEnum.FAILED
            r_err.intake_rejection_reason = f"EXECUTION_ERROR: {str(exc)[:240]}"
            db.commit()
        return {"run_id": run_id, "status": "FAILED", "error": str(exc)[:240]}
    finally:
        db.close()


@celery_app.task(name="app.worker.consume_sqs_intake_task")
def consume_sqs_intake_task() -> dict[str, int]:
    from app.services.intake_service import consume_sqs_intake_events

    db = SessionLocal()
    try:
        runs = consume_sqs_intake_events(db)
        return {"runs_triggered": len(runs)}
    finally:
        db.close()


@celery_app.task(name="app.worker.poll_landing_buckets_task")
def poll_landing_buckets_task() -> dict[str, int]:
    from app.services.intake_service import poll_all_partners_landing

    db = SessionLocal()
    try:
        runs = poll_all_partners_landing(db)
        return {"runs_triggered": len(runs)}
    finally:
        db.close()


@celery_app.task(name="app.worker.run_retention_purge_task")
def run_retention_purge_task() -> dict[str, int]:
    from app.services.operations_service import cleanup_expired_records, execute_retention_purge

    db = SessionLocal()
    try:
        purge_res = execute_retention_purge(db, actor=None)
        cleanup_res = cleanup_expired_records(db, actor=None)
        return {**purge_res, **cleanup_res}
    finally:
        db.close()


@celery_app.task(name="app.worker.run_expired_cleanup_task")
def run_expired_cleanup_task() -> dict[str, int]:
    from app.services.operations_service import cleanup_expired_records

    db = SessionLocal()
    try:
        return cleanup_expired_records(db, actor=None)
    finally:
        db.close()
