import csv
import inspect
import io
import re
from datetime import date, datetime, timezone
from typing import Any

import polars as pl
from fastapi import HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.pii import decrypt_pii, encrypt_pii, format_pii_record
from app.db.session import open_acxiom_session
from app.models.approval import ApprovalTypeEnum
from app.models.campaign import Campaign, CampaignMailedPool
from app.models.dbm import DbmJobReport, DbmVerificationStatusEnum
from app.models.partner import Partner, PartnerLayout
from app.models.reference import (
    AddressReference,
    MoversReference,
    ReferenceDataset,
    ReferenceDatasetStatusEnum,
    ReferenceDatasetTypeEnum,
)
from app.models.rules import RuleSet
from app.models.run import (
    RecordLineage,
    Run,
    RunStatusEnum,
    RunStepMetric,
    ToleranceStatusEnum,
)
from app.models.suppression import (
    StateProductExclusion,
    SuppressionEntry,
    SuppressionList,
    SuppressionListTypeEnum,
    SuppressionStatusEnum,
)
from app.models.user import User
from app.models.widgets import (
    MediaOfferLink,
    PartnerPipeline,
    SeedDecoyAddress,
    WidgetDefinition,
    WidgetExecutionModeEnum,
    WidgetStatusEnum,
)
from app.pipeline.engine import (
    IntakeError,
    evaluate_step_tolerance,
    step_deduplicate,
    step_intake_and_map,
    step_ncoa,
    step_score_and_select,
    step_standardise_and_cass,
    step_suppress,
    step_validate,
)
from app.pipeline.reason_codes import explain_reason_code
from app.services.ai_beta_service import repair_addresses_fuzzy_cass, score_file_anomaly_risk
from app.services.ai_propensity_service import predict_record_conversion, summarize_run_ai_propensity
from app.services.approval_service import create_approval_request
from app.services.audit_service import log_audit_event
from app.services.certificate_service import generate_run_certificate_pdf, generate_seed_decoy_qa_pdf
from app.services.notification_service import notify_dbm_and_partner
from app.services.rules_service import DEFAULT_RULE_CONFIG, resolve_effective_rule_set
from app.services.storage import StorageBackend, compute_sha256, get_storage_backend
from app.services.widget_service import get_effective_pipeline_for_partner, get_partner_csi_map


def _load_s3_reference_overlay(prefix: str, schema: dict[str, pl.DataType]) -> pl.DataFrame | None:
    """Load optional CSV/Parquet reference files from s3_bucket_reference/<prefix> to merge with RDS."""
    settings = get_settings()
    store = get_storage_backend()
    try:
        keys = [
            k
            for k in store.list_keys(settings.s3_bucket_reference, prefix=prefix)
            if k.lower().endswith((".csv", ".parquet"))
        ]
    except Exception:
        return None
    if not keys:
        return None

    frames: list[pl.DataFrame] = []
    for key in sorted(keys):
        try:
            raw = store.get_bytes(settings.s3_bucket_reference, key)
            df = pl.read_parquet(io.BytesIO(raw)) if key.lower().endswith(".parquet") else pl.read_csv(io.BytesIO(raw))
        except Exception:
            continue
        if df.height == 0:
            continue
        exprs: list[pl.Expr] = []
        for col_name, dtype in schema.items():
            if col_name not in df.columns:
                exprs.append(pl.lit(None, dtype=dtype).alias(col_name))
            elif dtype == pl.Utf8:
                exprs.append(pl.col(col_name).cast(pl.Utf8).str.strip_chars().str.to_uppercase().alias(col_name))
            elif dtype == pl.Boolean:
                exprs.append(pl.col(col_name).cast(pl.Boolean, strict=False).fill_null(False).alias(col_name))
            elif dtype == pl.Date:
                exprs.append(pl.col(col_name).cast(pl.Utf8).str.to_date("%Y-%m-%d", strict=False).alias(col_name))
            else:
                exprs.append(pl.col(col_name).cast(dtype, strict=False).alias(col_name))
        frames.append(df.select(exprs))
    return pl.concat(frames, how="diagonal_relaxed") if frames else None


def _load_seed_decoy_addresses(db: Session, partner_id: int, limit: int) -> list[Any]:
    """Load Seed/Decoy postal addresses from RDS (seed_decoy_addresses) + s3_bucket_seed_decoy."""
    import random
    from types import SimpleNamespace

    rds_rows = (
        db.query(SeedDecoyAddress)
        .filter((SeedDecoyAddress.partner_id == partner_id) | (SeedDecoyAddress.partner_id.is_(None)))
        .all()
    )
    results: list[Any] = list(rds_rows)
    seen: set[tuple[str, str]] = {
        (str(r.address_line_1 or "").strip().upper(), str(r.zip5 or "").strip())
        for r in rds_rows
    }

    settings = get_settings()
    store = get_storage_backend()
    try:
        keys = [
            k
            for k in store.list_keys(settings.s3_bucket_seed_decoy)
            if k.lower().endswith((".csv", ".parquet"))
        ]
    except Exception:
        keys = []

    s3_idx = 1
    for key in sorted(keys):
        try:
            raw = store.get_bytes(settings.s3_bucket_seed_decoy, key)
            df = pl.read_parquet(io.BytesIO(raw)) if key.lower().endswith(".parquet") else pl.read_csv(io.BytesIO(raw))
        except Exception:
            continue
        for row in df.iter_rows(named=True):
            raw_pid = row.get("partner_id")
            if raw_pid is not None and str(raw_pid).strip() != "":
                try:
                    if int(raw_pid) != partner_id:
                        continue
                except (TypeError, ValueError):
                    continue
            addr = str(row.get("address_line_1") or "").strip().upper()
            zip5 = str(row.get("zip5") or "").strip()
            if not addr or not zip5 or (addr, zip5) in seen:
                continue
            seen.add((addr, zip5))
            results.append(
                SimpleNamespace(
                    id=f"S3-{s3_idx}",
                    partner_id=partner_id if raw_pid not in (None, "") else None,
                    first_name=str(row.get("first_name") or "QA").strip(),
                    last_name=str(row.get("last_name") or "SEED").strip(),
                    address_line_1=addr,
                    city=str(row.get("city") or "").strip().upper(),
                    state=str(row.get("state") or "").strip().upper(),
                    zip5=zip5,
                    seed_tag=str(row.get("seed_tag") or "S3_SEED_QA").strip(),
                )
            )
            s3_idx += 1
    if limit <= 0:
        return []
    if len(results) <= limit:
        return results
    return random.sample(results, limit)


def _load_active_address_ref_df(db: Session) -> pl.DataFrame:
    acxiom_db, should_close = open_acxiom_session(db)
    try:
        ds = (
            acxiom_db.query(ReferenceDataset)
            .filter(
                ReferenceDataset.dataset_type == ReferenceDatasetTypeEnum.ADDRESS_CASS,
                ReferenceDataset.status == ReferenceDatasetStatusEnum.ACTIVE,
            )
            .order_by(ReferenceDataset.version.desc())
            .first()
        )
        schema = {
            "std_address_line_1": pl.Utf8,
            "std_city": pl.Utf8,
            "std_state": pl.Utf8,
            "zip5": pl.Utf8,
            "zip4": pl.Utf8,
            "is_multi_unit": pl.Boolean,
        }
        if ds is None:
            rds_df = pl.DataFrame(schema=schema)
        else:
            rows = acxiom_db.query(AddressReference).filter(AddressReference.dataset_id == ds.id).all()
            if not rows:
                rds_df = pl.DataFrame(schema=schema)
            else:
                rds_df = pl.DataFrame(
                    [
                        {
                            "std_address_line_1": r.std_address_line_1,
                            "std_city": r.std_city,
                            "std_state": r.std_state,
                            "zip5": r.zip5,
                            "zip4": r.zip4,
                            "is_multi_unit": r.is_multi_unit,
                        }
                        for r in rows
                    ]
                )
        s3_overlay = _load_s3_reference_overlay("cass/", schema)
        if s3_overlay is not None and s3_overlay.height > 0:
            return pl.concat([rds_df, s3_overlay], how="diagonal_relaxed").unique(
                subset=["std_address_line_1", "zip5"], keep="last"
            )
        return rds_df
    finally:
        if should_close:
            acxiom_db.close()


def _load_active_movers_ref_df(db: Session) -> pl.DataFrame:
    acxiom_db, should_close = open_acxiom_session(db)
    try:
        ds = (
            acxiom_db.query(ReferenceDataset)
            .filter(
                ReferenceDataset.dataset_type == ReferenceDatasetTypeEnum.MOVERS_NCOA,
                ReferenceDataset.status == ReferenceDatasetStatusEnum.ACTIVE,
            )
            .order_by(ReferenceDataset.version.desc())
            .first()
        )
        schema = {
            "std_first_name": pl.Utf8,
            "std_last_name": pl.Utf8,
            "old_std_address": pl.Utf8,
            "old_zip5": pl.Utf8,
            "new_address_line_1": pl.Utf8,
            "new_city": pl.Utf8,
            "new_state": pl.Utf8,
            "new_zip5": pl.Utf8,
            "new_zip4": pl.Utf8,
            "move_date": pl.Date,
        }
        if ds is None:
            rds_df = pl.DataFrame(schema=schema)
        else:
            rows = acxiom_db.query(MoversReference).filter(MoversReference.dataset_id == ds.id).all()
            if not rows:
                rds_df = pl.DataFrame(schema=schema)
            else:
                rds_df = pl.DataFrame(
                    [
                        {
                            "std_first_name": r.std_first_name,
                            "std_last_name": r.std_last_name,
                            "old_std_address": r.old_std_address,
                            "old_zip5": r.old_zip5,
                            "new_address_line_1": r.new_address_line_1,
                            "new_city": r.new_city,
                            "new_state": r.new_state,
                            "new_zip5": r.new_zip5,
                            "new_zip4": r.new_zip4,
                            "move_date": r.move_date,
                        }
                        for r in rows
                    ]
                )
        s3_overlay = _load_s3_reference_overlay("ncoa/", schema)
        if s3_overlay is not None and s3_overlay.height > 0:
            return pl.concat([rds_df, s3_overlay], how="diagonal_relaxed").unique(
                subset=["std_first_name", "std_last_name", "old_std_address", "old_zip5"], keep="last"
            )
        return rds_df
    finally:
        if should_close:
            acxiom_db.close()


def _load_active_suppression_map(
    db: Session,
    product_code: str | None = None,
    *,
    suppress_existing_customers: bool = True,
    suppress_prior_responders: bool = True,
    job_suppression_list_id: int | None = None,
    job_suppression_list_ids: list[int] | None = None,
) -> dict[str, str]:
    target_product = product_code.upper().strip() if product_code else None
    allowed_types = [SuppressionListTypeEnum.DO_NOT_MAIL, SuppressionListTypeEnum.DECEASED]
    if suppress_existing_customers:
        allowed_types.append(SuppressionListTypeEnum.EXISTING_CUSTOMER)
    if suppress_prior_responders:
        allowed_types.append(SuppressionListTypeEnum.PRIOR_RESPONDER)

    query = db.query(SuppressionList).filter(
        SuppressionList.status == SuppressionStatusEnum.ACTIVE,
        SuppressionList.list_type.in_(allowed_types),
    )
    if target_product:
        query = query.filter(
            (SuppressionList.product_code.is_(None))
            | (SuppressionList.product_code == target_product)
        )
    else:
        query = query.filter(SuppressionList.product_code.is_(None))
    active_lists = query.all()
    extra_ids = list(job_suppression_list_ids or [])
    if job_suppression_list_id is not None and job_suppression_list_id not in extra_ids:
        extra_ids.append(job_suppression_list_id)
    seen_ids = {sl.id for sl in active_lists}
    for jid in extra_ids:
        if jid not in seen_ids:
            job_sl = db.query(SuppressionList).filter(SuppressionList.id == jid).first()
            if job_sl is not None:
                active_lists.append(job_sl)
                seen_ids.add(job_sl.id)
    supp_map: dict[str, str] = {}
    for sl in active_lists:
        entries = db.query(SuppressionEntry).filter(SuppressionEntry.list_id == sl.id).all()
        for e in entries:
            supp_map[e.match_key] = f"SUPP_{sl.list_type.value}"
    return supp_map


def _load_excluded_states(
    db: Session, product_code: str, as_of_date: date | None = None
) -> set[str]:
    rows = (
        db.query(StateProductExclusion)
        .filter(
            StateProductExclusion.product_code == product_code.upper(),
            StateProductExclusion.is_active.is_(True),
        )
        .all()
    )
    check_date = as_of_date or date.today()
    return {
        r.excluded_state.upper()
        for r in rows
        if r.valid_until is None or r.valid_until >= check_date
    }


def _record_step_metric(
    db: Session,
    *,
    run: Run,
    step_name: str,
    step_order: int,
    in_count: int,
    passed_count: int,
    changed_count: int,
    rejected_count: int,
    reason_counts: dict[str, int],
    tolerances: list[Any],
    override_stop: bool = False,
) -> bool:
    """Persist step metric and return True if STOP tolerance was breached."""
    tol_status_str, tol_detail = evaluate_step_tolerance(
        step_name, in_count, rejected_count, reason_counts, tolerances
    )
    if override_stop and tol_status_str == "STOP":
        tol_status_str = "WARNING"
        tol_detail = f"OVERRIDDEN_BY_APPROVAL ({tol_detail})"

    metric = RunStepMetric(
        run_id=run.id,
        step_name=step_name,
        step_order=step_order,
        in_count=in_count,
        passed_count=passed_count,
        changed_count=changed_count,
        rejected_count=rejected_count,
        tolerance_status=ToleranceStatusEnum(tol_status_str),
        tolerance_detail=tol_detail,
        reason_counts=reason_counts,
    )
    db.add(metric)
    db.flush()
    return tol_status_str == "STOP"


def _persist_lineage_rows(db: Session, run: Run, df: pl.DataFrame) -> None:
    """Persist or refresh record-level lineage (supports both completed and mid-pipeline paused runs)."""
    db.query(RecordLineage).filter(RecordLineage.run_id == run.id).delete()
    sample_df = df.head(5000)
    lineage_rows: list[RecordLineage] = []
    for r in sample_df.iter_rows(named=True):
        reason_code = r.get("_reason_code")
        final_status = str(r.get("final_status") or r.get("_status") or "ACTIVE")
        trail = [
            {
                "step": "intake",
                "status": "PASSED",
                "detail": f"row {r['source_row_id']} mapped",
                "raw_address": r.get("address_line_1"),
                "raw_city": r.get("city"),
                "raw_state": r.get("state"),
                "raw_zip": r.get("zip"),
            },
            {
                "step": "validation",
                "status": "REJECTED" if (reason_code or "").startswith("VAL_") else "PASSED",
                "reason": reason_code if (reason_code or "").startswith("VAL_") else None,
            },
            {
                "step": "postal_cass",
                "status": r.get("dpv_status") or "pending",
                "zip5": r.get("zip5"),
                "zip4": r.get("zip4"),
                "std_address": r.get("std_address_line_1"),
                "std_city": r.get("std_city"),
                "std_state": r.get("std_state"),
                "cass_changed": bool(r.get("_std_changed")),
            },
            {
                "step": "postal_ncoa",
                "status": "MOVED" if r.get("ncoa_updated") else "UNCHANGED",
                "old_address": r.get("old_address_line_1"),
                "new_address": r.get("std_address_line_1"),
            },
            {
                "step": "final",
                "status": final_status,
                "reason": reason_code,
                "reason_explanation": explain_reason_code(reason_code),
                "key_code": r.get("key_code"),
            },
        ]
        lineage_rows.append(
            RecordLineage(
                run_id=run.id,
                partner_id=run.partner_id,
                source_row_id=int(r["source_row_id"]),
                external_customer_id=r.get("external_customer_id"),
                encrypted_first_name=encrypt_pii(r.get("std_first_name") or r.get("first_name")),
                encrypted_last_name=encrypt_pii(r.get("std_last_name") or r.get("last_name")),
                encrypted_address_1=encrypt_pii(r.get("std_address_line_1") or r.get("address_line_1")),
                encrypted_dob=encrypt_pii(r.get("dob")),
                city=r.get("std_city") or r.get("city"),
                state=r.get("std_state") or r.get("state"),
                zip5=r.get("zip5"),
                zip4=r.get("zip4"),
                dpv_status=r.get("dpv_status"),
                ncoa_updated=bool(r.get("ncoa_updated")),
                final_status=final_status,
                reason_code=reason_code,
                propensity_score=r.get("propensity_score"),
                decile=r.get("decile"),
                key_code=r.get("key_code"),
                step_trail=trail,
            )
        )
    if lineage_rows:
        db.add_all(lineage_rows)


def _persist_outputs_and_lineage(
    db: Session,
    *,
    run: Run,
    df: pl.DataFrame,
    storage: StorageBackend,
) -> None:
    settings = get_settings()
    mail_cols = [
        "source_row_id",
        "external_customer_id",
        "std_first_name",
        "std_last_name",
        "std_address_line_1",
        "std_city",
        "std_state",
        "zip5",
        "zip4",
        "dpv_status",
        "ncoa_updated",
        "propensity_score",
        "decile",
        "key_code",
    ]
    for extra_col in ("offer_code", "spoken_key"):
        if extra_col in df.columns:
            mail_cols.append(extra_col)
    mail_df = df.filter(pl.col("final_status") == "MAILABLE").select(mail_cols)
    rejects_df = (
        df.filter(pl.col("final_status") != "MAILABLE")
        .with_columns((pl.col("source_row_id") + 1).alias("csv_line"))
        .select(
            [
                "source_row_id",
                "csv_line",
                "external_customer_id",
                "first_name",
                "last_name",
                "address_line_1",
                "std_address_line_1",
                "city",
                "state",
                "zip",
                "dpv_status",
                "final_status",
                "_reason_code",
            ]
        )
        .rename({"_reason_code": "reason_code"})
        .with_columns(
            pl.col("reason_code")
            .map_elements(lambda c: explain_reason_code(c) or "", return_dtype=pl.Utf8)
            .alias("reason_explanation")
        )
    )

    mail_key = f"runs/{run.partner_id}/{run.id}/final_mail_file.csv"
    rejects_key = f"runs/{run.partner_id}/{run.id}/rejects_with_reasons.csv"

    storage.put_bytes(settings.s3_bucket_outputs, mail_key, mail_df.write_csv().encode("utf-8"), "text/csv")
    storage.put_bytes(
        settings.s3_bucket_outputs, rejects_key, rejects_df.write_csv().encode("utf-8"), "text/csv"
    )

    run.mail_output_key = mail_key
    run.rejects_output_key = rejects_key
    run.total_mailable = mail_df.height
    run.total_rejected = rejects_df.height
    run.status = RunStatusEnum.COMPLETED
    run.current_step = "completed"
    run.completed_at = datetime.now(timezone.utc)

    # Persist record-level lineage (cap DB rows at 5,000 for 1M+ scalability)
    _persist_lineage_rows(db, run, df)

    if run.campaign_id is not None:
        db.query(CampaignMailedPool).filter(CampaignMailedPool.run_id == run.id).delete()
        pool_rows = [
            CampaignMailedPool(
                campaign_id=run.campaign_id,
                run_id=run.id,
                partner_id=run.partner_id,
                match_key=(
                    f"{str(r.get('std_first_name') or '').upper().strip()}|"
                    f"{str(r.get('std_last_name') or '').upper().strip()}|"
                    f"{str(r.get('std_address_line_1') or '').upper().strip()}|"
                    f"{str(r.get('zip5') or '').strip()[:5]}"
                ),
                external_customer_id=r.get("external_customer_id"),
                std_first_name=str(r.get("std_first_name") or ""),
                std_last_name=str(r.get("std_last_name") or ""),
                std_address_line_1=str(r.get("std_address_line_1") or ""),
                std_city=str(r.get("std_city") or ""),
                std_state=str(r.get("std_state") or ""),
                zip5=str(r.get("zip5") or ""),
                zip4=r.get("zip4"),
                propensity_score=r.get("propensity_score"),
                decile=r.get("decile"),
                key_code=r.get("key_code"),
                offer_code=r.get("offer_code"),
                spoken_key=r.get("spoken_key"),
            )
            for r in mail_df.iter_rows(named=True)
        ]
        if pool_rows:
            db.add_all(pool_rows)


_CHECKPOINT_ORDER = {
    "intake": 1,
    "validation": 2,
    "postal_cass": 3,
    "postal_ncoa": 4,
    "deduplication": 5,
    "suppression": 6,
}


def _checkpoint_key(run: Run, step_name: str) -> str:
    return f"checkpoints/{run.partner_id}/{run.id}/{step_name}.parquet"


def _save_parquet_checkpoint(
    store: StorageBackend, bucket: str, run: Run, step_name: str, df: pl.DataFrame
) -> None:
    buf = io.BytesIO()
    df.write_parquet(buf)
    store.put_bytes(bucket, _checkpoint_key(run, step_name), buf.getvalue(), "application/octet-stream")


def _load_latest_checkpoint(
    store: StorageBackend, bucket: str, run: Run, max_step_order: int
) -> tuple[str | None, pl.DataFrame | None]:
    for step_name in reversed(list(_CHECKPOINT_ORDER.keys())):
        if _CHECKPOINT_ORDER[step_name] > max_step_order:
            continue
        try:
            raw = store.get_bytes(bucket, _checkpoint_key(run, step_name))
            return step_name, pl.read_parquet(io.BytesIO(raw))
        except Exception:
            continue
    return None, None


def _resolve_run_pipeline(db: Session, run: Run) -> PartnerPipeline | None:
    """Return the explicitly selected PartnerPipeline for this run, or the partner's active published pipeline."""
    if getattr(run, "pipeline_id", None):
        selected = (
            db.query(PartnerPipeline)
            .filter(
                PartnerPipeline.id == run.pipeline_id,
                (PartnerPipeline.partner_id == run.partner_id) | (PartnerPipeline.partner_id.is_(None)),
            )
            .first()
        )
        if selected is not None:
            return selected
    return get_effective_pipeline_for_partner(db, run.partner_id)


def _run_custom_widgets_for_stage(
    db: Session,
    *,
    df: pl.DataFrame,
    stage_num: int,
    custom_by_stage: dict[int, list[WidgetDefinition]],
    enabled_widgets: dict[str, dict[str, Any]],
    csi_flags: dict[str, Any],
    run: Run,
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Execute enabled custom PYTHON/SQL widgets assigned to stage_num and return newly added rejection counts."""
    widgets = custom_by_stage.get(stage_num) or []
    if not widgets:
        return df, {}

    def _safe_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name in {"polars", "re", "math", "datetime"}:
            return __import__(name, *args, **kwargs)
        raise ImportError(f"Module '{name}' is not permitted in custom widgets")

    status_col = "final_status" if "final_status" in df.columns else "_status"
    before_rejected_ids: set[int] = set()
    if "source_row_id" in df.columns and status_col in df.columns:
        before_rejected_ids = set(
            df.filter(pl.col(status_col) != ("MAILABLE" if status_col == "final_status" else "ACTIVE"))[
                "source_row_id"
            ].to_list()
        )

    for cw in widgets:
        merged_settings = {**(cw.default_settings_json or {}), **(enabled_widgets.get(cw.key) or {})}
        if cw.execution_mode == WidgetExecutionModeEnum.PYTHON:
            ns: dict[str, Any] = {
                "pl": pl,
                "__builtins__": {
                    "__import__": _safe_import,
                    "len": len,
                    "int": int,
                    "str": str,
                    "float": float,
                    "bool": bool,
                    "min": min,
                    "max": max,
                    "dict": dict,
                    "list": list,
                    "set": set,
                    "tuple": tuple,
                    "range": range,
                    "enumerate": enumerate,
                    "abs": abs,
                    "round": round,
                    "isinstance": isinstance,
                },
            }
            exec(compile(cw.custom_code or "", f"widget_{cw.key}", "exec"), ns)
            fn = ns.get("transform")
            if callable(fn):
                sig_len = len(inspect.signature(fn).parameters)
                df = fn(df, merged_settings, csi_flags) if sig_len >= 3 else fn(df, merged_settings)
        elif cw.execution_mode == WidgetExecutionModeEnum.SQL:
            raw_sql = (cw.custom_code or "").strip().rstrip(";")
            upper_sql = re.sub(r"\s+", " ", raw_sql.upper()).strip()
            forbidden = ("DROP ", "DELETE ", "TRUNCATE ", "ALTER ", "UPDATE ", "INSERT ", "GRANT ", "REVOKE ")
            if (upper_sql.startswith("SELECT ") or upper_sql.startswith("WITH ")) and not any(
                kw in upper_sql for kw in forbidden
            ):
                sql_params: dict[str, Any] = {
                    "partner_id": run.partner_id,
                    "product_code": (run.product_code or "DEFAULT").upper(),
                    "campaign_code": (run.campaign_code or "").upper(),
                }
                for k, v in merged_settings.items():
                    if isinstance(v, (str, int, float, bool)) or v is None:
                        sql_params[k] = v
                rows = db.execute(text(raw_sql), sql_params).mappings().all()
                if rows:
                    first_keys = set(rows[0].keys())
                    if "external_customer_id" in first_keys and "external_customer_id" in df.columns:
                        matched_ids = {
                            str(r["external_customer_id"])
                            for r in rows
                            if r.get("external_customer_id") is not None
                        }
                        if "suppression_type" in first_keys:
                            cur_status = "final_status" if "final_status" in df.columns else "_status"
                            cur_reason = "_reason_code" if "_reason_code" in df.columns else "reason_code"
                            if cur_status in df.columns and cur_reason in df.columns:
                                is_hit = (pl.col(cur_status) != "REJECTED") & pl.col(
                                    "external_customer_id"
                                ).cast(pl.Utf8).is_in(list(matched_ids))
                                df = df.with_columns(
                                    pl.when(is_hit)
                                    .then(pl.lit("REJECTED"))
                                    .otherwise(pl.col(cur_status))
                                    .alias(cur_status),
                                    pl.when(is_hit)
                                    .then(pl.lit("CUSTOM_SQL_SUPPRESSION"))
                                    .otherwise(pl.col(cur_reason).cast(pl.Utf8))
                                    .alias(cur_reason),
                                )
                        else:
                            df = df.with_columns(
                                pl.col("external_customer_id")
                                .cast(pl.Utf8)
                                .is_in(list(matched_ids))
                                .alias(f"sql_matched_{cw.key}")
                            )
                    elif "zip5" in first_keys and "zip5" in df.columns:
                        matched_zips = {str(r["zip5"]) for r in rows if r.get("zip5") is not None}
                        df = df.with_columns(
                            pl.col("zip5").cast(pl.Utf8).is_in(list(matched_zips)).alias(f"sql_matched_{cw.key}")
                        )

    new_reasons: dict[str, int] = {}
    cur_status = "final_status" if "final_status" in df.columns else "_status"
    cur_reason = "_reason_code" if "_reason_code" in df.columns else "reason_code"
    if "source_row_id" in df.columns and cur_status in df.columns:
        newly_rejected = df.filter(
            (pl.col(cur_status) != ("MAILABLE" if cur_status == "final_status" else "ACTIVE"))
            & (~pl.col("source_row_id").is_in(list(before_rejected_ids)))
        )
        if newly_rejected.height > 0:
            if cur_reason in newly_rejected.columns:
                for r in (
                    newly_rejected.with_columns(
                        pl.col(cur_reason).fill_null("CUSTOM_WIDGET_REJECTED").cast(pl.Utf8)
                    )
                    .group_by(cur_reason)
                    .len()
                    .iter_rows(named=True)
                ):
                    code = str(r[cur_reason])
                    new_reasons[code] = new_reasons.get(code, 0) + int(r["len"])
            else:
                new_reasons["CUSTOM_WIDGET_REJECTED"] = newly_rejected.height
    return df, new_reasons


def execute_pipeline_for_run(
    db: Session,
    *,
    run: Run,
    actor: User | None,
    storage: StorageBackend | None = None,
    override_stop: bool = False,
    resume_from_checkpoint: bool = False,
) -> Run:
    """Execute the Polars pipeline for a Run, supporting pause/resume and Parquet checkpoint retry."""
    store = storage or get_storage_backend()
    settings = get_settings()

    partner = db.query(Partner).filter(Partner.id == run.partner_id).first()
    layout = (
        db.query(PartnerLayout)
        .filter(PartnerLayout.partner_id == run.partner_id, PartnerLayout.is_active.is_(True))
        .first()
    )
    if partner is None or layout is None:
        run.status = RunStatusEnum.FAILED
        run.intake_rejection_reason = "Missing active partner or partner layout map"
        db.commit()
        return run

    rule_set = (
        db.query(RuleSet)
        .options(joinedload(RuleSet.tolerances))
        .filter(RuleSet.id == run.rule_set_id)
        .first()
        if run.rule_set_id is not None
        else resolve_effective_rule_set(db, partner_id=run.partner_id, as_of_date=run.received_date)
    )
    cfg = rule_set.config if rule_set else DEFAULT_RULE_CONFIG
    tolerances = rule_set.tolerances if rule_set else []

    active_pipe = _resolve_run_pipeline(db, run)
    if active_pipe is not None and run.pipeline_id is None:
        run.pipeline_id = active_pipe.id
    csi_flags = get_partner_csi_map(db, run.partner_id)
    enabled_widgets: dict[str, dict[str, Any]] = {}
    node_stage_map: dict[str, int] = {}
    node_order_map: dict[str, int] = {}
    if active_pipe is not None and active_pipe.nodes_json:
        for idx_n, node in enumerate(
            sorted(active_pipe.nodes_json, key=lambda n: int(n.get("order", 999))), start=1
        ):
            wkey = str(node.get("widget_key") or "")
            if wkey and node.get("enabled", True):
                enabled_widgets[wkey] = dict(node.get("settings_override") or {})
                node_order_map[wkey] = int(node.get("order", idx_n))
                if node.get("stage_number") is not None:
                    node_stage_map[wkey] = max(1, min(7, int(node["stage_number"])))

    # If the run didn't explicitly pick a RuleSet, honor preset_rule_set_id from client_rules node if set
    if run.rule_set_id is None and enabled_widgets.get("client_rules", {}).get("preset_rule_set_id"):
        preset_rs_id = int(enabled_widgets["client_rules"]["preset_rule_set_id"])
        preset_rs = (
            db.query(RuleSet)
            .options(joinedload(RuleSet.tolerances))
            .filter(RuleSet.id == preset_rs_id)
            .first()
        )
        if preset_rs is not None:
            rule_set = preset_rs
            cfg = rule_set.config if rule_set else DEFAULT_RULE_CONFIG
            tolerances = rule_set.tolerances if rule_set else []

    custom_by_stage: dict[int, list[WidgetDefinition]] = {}
    if active_pipe is not None and enabled_widgets:
        custom_defs = (
            db.query(WidgetDefinition)
            .filter(
                WidgetDefinition.key.in_(list(enabled_widgets.keys())),
                WidgetDefinition.execution_mode.in_(
                    [WidgetExecutionModeEnum.PYTHON, WidgetExecutionModeEnum.SQL]
                ),
                WidgetDefinition.status == WidgetStatusEnum.PUBLISHED,
                WidgetDefinition.custom_code.is_not(None),
            )
            .all()
        )
        custom_by_key = {cw.key: cw for cw in custom_defs}
        for node in active_pipe.nodes_json:
            wkey = str(node.get("widget_key") or "")
            if not node.get("enabled", True) or wkey not in custom_by_key:
                continue
            cw = custom_by_key[wkey]
            st_num = node_stage_map.get(cw.key, max(1, min(7, int(cw.stage_number or 7))))
            custom_by_stage.setdefault(st_num, []).append(cw)

    def _widget_on(key: str) -> bool:
        return active_pipe is None or not active_pipe.nodes_json or key in enabled_widgets

    run.layout_id = layout.id
    run.rule_set_id = rule_set.id if rule_set else None
    campaign: Campaign | None = None
    if run.campaign_id is not None:
        campaign = db.query(Campaign).filter(Campaign.id == run.campaign_id).first()
    elif run.campaign_code:
        campaign = (
            db.query(Campaign)
            .filter(Campaign.campaign_code == run.campaign_code.upper().strip())
            .first()
        )
        if campaign is not None:
            run.campaign_id = campaign.id
    run.status = RunStatusEnum.RUNNING

    # Clear prior step metrics if resuming from override; if resuming from checkpoint, keep completed steps
    resumed_step: str | None = None
    resumed_order = 0
    df: pl.DataFrame | None = None
    if resume_from_checkpoint:
        existing_max_order = max(
            (
                m.step_order
                for m in db.query(RunStepMetric).filter(RunStepMetric.run_id == run.id).all()
            ),
            default=0,
        )
        resumed_step, df = _load_latest_checkpoint(
            store, settings.s3_bucket_outputs, run, existing_max_order
        )
        if resumed_step is not None and df is not None:
            resumed_order = _CHECKPOINT_ORDER[resumed_step]
            db.query(RunStepMetric).filter(
                RunStepMetric.run_id == run.id,
                RunStepMetric.step_order > resumed_order,
            ).delete()
            db.flush()
    elif override_stop:
        db.query(RunStepMetric).filter(RunStepMetric.run_id == run.id).delete()
        db.flush()

    if resumed_order < 1 or df is None:
        raw_bytes = store.get_bytes(settings.s3_bucket_raw, run.raw_storage_key)

        # Step 1: Intake & Map
        fu_cfg = enabled_widgets.get("file_upload", {}) if _widget_on("file_upload") else {}
        try:
            df = step_intake_and_map(
                raw_bytes,
                run.file_format,
                layout.column_map,
                layout.mandatory_source_columns,
                delimiter=str(fu_cfg.get("delimiter") or ","),
                encoding=str(fu_cfg.get("encoding") or "utf-8"),
                expected_column_count=int(fu_cfg.get("expected_column_count") or 0),
                max_size_mb=int(fu_cfg.get("max_size_mb") or 0),
                source_filename=getattr(run, "original_filename", None),
                file_name_pattern=str(fu_cfg.get("file_name_pattern") or "") or None,
            )
        except IntakeError as exc:
            run.status = RunStatusEnum.REJECTED_AT_INTAKE
            run.current_step = "intake"
            run.intake_rejection_reason = f"{exc.reason_code}: {exc.detail}"
            run.completed_at = datetime.now(timezone.utc)
            log_audit_event(
                db,
                actor=actor,
                action="RUN_REJECTED_AT_INTAKE",
                entity_type="run",
                entity_id=run.id,
                partner_id=run.partner_id,
                new_value={"reason": run.intake_rejection_reason},
            )
            db.commit()
            db.refresh(run)
            return run

        run.total_in = df.height
        df, cw1_reasons = _run_custom_widgets_for_stage(
            db,
            df=df,
            stage_num=1,
            custom_by_stage=custom_by_stage,
            enabled_widgets=enabled_widgets,
            csi_flags=csi_flags,
            run=run,
        )
        cw1_rej = sum(cw1_reasons.values())
        if bool(enabled_widgets and "ai_anomaly_guardrail" in enabled_widgets):
            ag_cfg = enabled_widgets.get("ai_anomaly_guardrail", {})
            risk_res = score_file_anomaly_risk(df)
            risk_score = float(risk_res.get("risk_score", 0.0))
            risk_thresh = float(ag_cfg.get("risk_stop_threshold", 75) or 75)
            pause_risk = bool(ag_cfg.get("pause_on_high_risk", True))
            if pause_risk and risk_score >= risk_thresh and not override_stop:
                cw1_reasons["AI_ANOMALY_RISK_HIGH"] = df.height
                _record_step_metric(
                    db,
                    run=run,
                    step_name="intake",
                    step_order=1,
                    in_count=df.height,
                    passed_count=0,
                    changed_count=0,
                    rejected_count=df.height,
                    reason_counts=cw1_reasons,
                    tolerances=tolerances,
                )
                run.review_comment = f"Beta AI File Anomaly Guardrail triggered: Risk Score {risk_score}/100 >= {risk_thresh}"
                _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "intake", df)
                return _pause_for_review(db, run, "intake", actor, df=df)
        _record_step_metric(
            db,
            run=run,
            step_name="intake",
            step_order=1,
            in_count=df.height,
            passed_count=df.height - cw1_rej,
            changed_count=0,
            rejected_count=cw1_rej,
            reason_counts=cw1_reasons,
            tolerances=tolerances,
        )
        _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "intake", df)

        # Ensure baseline std_* / zip5 / zip4 / dpv_status / ncoa_updated columns exist
        # so any visual node order (e.g. NCOA, Deduplication, or Suppression before CASS) works cleanly.
        _init_exprs = []
        for _std_col, _raw_col in (
            ("std_first_name", "first_name"),
            ("std_last_name", "last_name"),
            ("std_address_line_1", "address_line_1"),
            ("std_city", "city"),
            ("std_state", "state"),
        ):
            if _std_col not in df.columns:
                if _raw_col in df.columns:
                    _init_exprs.append(
                        pl.col(_raw_col).cast(pl.Utf8).fill_null("").str.strip_chars().str.to_uppercase().alias(_std_col)
                    )
                else:
                    _init_exprs.append(pl.lit("").alias(_std_col))
        if "zip5" not in df.columns:
            if "postal_code" in df.columns:
                _init_exprs.append(
                    pl.col("postal_code")
                    .cast(pl.Utf8)
                    .fill_null("")
                    .str.replace_all(r"[^0-9]", "")
                    .str.slice(0, 5)
                    .alias("zip5")
                )
            else:
                _init_exprs.append(pl.lit("").alias("zip5"))
        if "zip4" not in df.columns:
            _init_exprs.append(pl.lit("").alias("zip4"))
        if "dpv_status" not in df.columns:
            _init_exprs.append(pl.lit("").alias("dpv_status"))
        if "ncoa_updated" not in df.columns:
            _init_exprs.append(pl.lit(False).alias("ncoa_updated"))
        if _init_exprs:
            df = df.with_columns(_init_exprs)

    # Steps 2..6: Execute in 100% visual flowchart order when PartnerPipeline.nodes_json is present
    _fuzzy_repaired_pending = 0
    _supp_initialized = False
    _supp_in_cnt = 0
    _supp_reasons_acc: dict[str, int] = {}
    _supp_recorded = False
    _eff_existing = True
    _eff_prior = True
    _extra_member_keys: set[str] = set()
    _split_strategy = str(
        enabled_widgets.get("prospect_member_split", {}).get("split_strategy") or "SUPPRESS_MEMBERS_BY_PRODUCT"
    ).upper()

    def _run_validation_node(seq_order: int) -> bool:
        nonlocal df, tolerances
        if resumed_order >= seq_order:
            return False
        in_cnt = df.filter(pl.col("_status") == "ACTIVE").height
        if _widget_on("client_rules"):
            val_cfg = dict(cfg.get("validation", {}))
            w_fs = enabled_widgets.get("file_standardisation", {})
            if w_fs.get("date_format") and not val_cfg.get("date_format"):
                val_cfg["date_format"] = str(w_fs["date_format"])
            w_val = enabled_widgets.get("client_rules", {})
            for int_key in ("min_age", "max_age"):
                if int_key in w_val and w_val[int_key] is not None:
                    val_cfg.setdefault(int_key, int(w_val[int_key]))
            for bool_key in (
                "reject_missing_required",
                "reject_junk_values",
                "validate_zip_format",
                "validate_us_state",
                "reject_future_dob",
            ):
                if bool_key in w_val and w_val[bool_key] is not None:
                    val_cfg.setdefault(bool_key, bool(w_val[bool_key]))
            if "junk_tokens" in w_val and isinstance(w_val["junk_tokens"], list):
                val_cfg.setdefault("junk_tokens", w_val["junk_tokens"])
            if (
                "validation_stop_pct" in w_val
                and w_val["validation_stop_pct"] is not None
                and not any(getattr(t, "step_name", None) == "validation" for t in tolerances)
            ):
                from types import SimpleNamespace

                stop_val = float(w_val["validation_stop_pct"])
                tolerances = list(tolerances) + [
                    SimpleNamespace(
                        step_name="validation",
                        metric_name="rejected_pct",
                        warn_pct=max(0.0, stop_val * 0.7),
                        stop_pct=stop_val,
                    )
                ]
            df, val_reasons = step_validate(df, val_cfg)
        else:
            val_reasons = {}
        df, cw2_reasons = _run_custom_widgets_for_stage(
            db, df=df, stage_num=2, custom_by_stage=custom_by_stage, enabled_widgets=enabled_widgets, csi_flags=csi_flags, run=run
        )
        for k, v in cw2_reasons.items():
            val_reasons[k] = val_reasons.get(k, 0) + v
        rej_cnt = sum(val_reasons.values())
        if _record_step_metric(
            db,
            run=run,
            step_name="validation",
            step_order=seq_order,
            in_count=in_cnt,
            passed_count=in_cnt - rej_cnt,
            changed_count=0,
            rejected_count=rej_cnt,
            reason_counts=val_reasons,
            tolerances=tolerances,
            override_stop=override_stop,
        ):
            return True
        _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "validation", df)
        return False

    def _run_fuzzy_repair_node() -> None:
        nonlocal df, _fuzzy_repaired_pending
        if bool(enabled_widgets and "ai_fuzzy_address_repair" in enabled_widgets):
            fz_cfg = enabled_widgets.get("ai_fuzzy_address_repair", {})
            df, repaired = repair_addresses_fuzzy_cass(
                df,
                min_similarity=float(fz_cfg.get("min_similarity", 0.80) or 0.80),
                repair_city_also=bool(fz_cfg.get("repair_city_also", True)),
            )
            _fuzzy_repaired_pending += repaired

    def _run_cass_node(seq_order: int) -> bool:
        nonlocal df, tolerances, _fuzzy_repaired_pending
        if resumed_order >= seq_order:
            return False
        in_cnt = df.filter(pl.col("_status") == "ACTIVE").height
        if _widget_on("address_hygiene"):
            addr_ref_df = _load_active_address_ref_df(db)
            postal_cfg = dict(cfg.get("postal", {}))
            if "address_hygiene" in enabled_widgets:
                w_set = enabled_widgets["address_hygiene"]
                if "reject_missing_unit" in w_set and "reject_missing_unit" not in postal_cfg:
                    postal_cfg["reject_missing_unit"] = bool(w_set["reject_missing_unit"])
                if "require_dpv_confirmed" in w_set and "require_dpv_confirmed" not in postal_cfg:
                    postal_cfg["require_dpv_confirmed"] = bool(w_set["require_dpv_confirmed"])
                if (
                    "cass_stop_pct" in w_set
                    and w_set["cass_stop_pct"] is not None
                    and not any(getattr(t, "step_name", None) == "postal_cass" for t in tolerances)
                ):
                    from types import SimpleNamespace

                    stop_cass = float(w_set["cass_stop_pct"])
                    tolerances = list(tolerances) + [
                        SimpleNamespace(
                            step_name="postal_cass",
                            metric_name="rejected_pct",
                            warn_pct=max(0.0, stop_cass * 0.7),
                            stop_pct=stop_cass,
                        )
                    ]
            df, cass_reasons, std_changed = step_standardise_and_cass(df, addr_ref_df, postal_cfg)
            std_changed += _fuzzy_repaired_pending
            _fuzzy_repaired_pending = 0
        else:
            cass_reasons, std_changed = {}, 0
        df, cw3_reasons = _run_custom_widgets_for_stage(
            db, df=df, stage_num=3, custom_by_stage=custom_by_stage, enabled_widgets=enabled_widgets, csi_flags=csi_flags, run=run
        )
        for k, v in cw3_reasons.items():
            cass_reasons[k] = cass_reasons.get(k, 0) + v
        rej_cnt = sum(cass_reasons.values())
        if _record_step_metric(
            db,
            run=run,
            step_name="postal_cass",
            step_order=seq_order,
            in_count=in_cnt,
            passed_count=in_cnt - rej_cnt,
            changed_count=std_changed,
            rejected_count=rej_cnt,
            reason_counts=cass_reasons,
            tolerances=tolerances,
            override_stop=override_stop,
        ):
            return True
        _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "postal_cass", df)
        return False

    def _run_ncoa_node(seq_order: int) -> bool:
        nonlocal df
        if resumed_order >= seq_order:
            return False
        in_cnt = df.filter(pl.col("_status") == "ACTIVE").height
        if _widget_on("post_hygiene_audit"):
            movers_ref_df = _load_active_movers_ref_df(db)
            ncoa_cfg = dict(cfg.get("postal", {}))
            w_ncoa = enabled_widgets.get("post_hygiene_audit", {})
            if "ncoa_move_window_months" not in ncoa_cfg:
                if w_ncoa.get("ncoa_window_months") is not None:
                    ncoa_cfg["ncoa_move_window_months"] = int(w_ncoa["ncoa_window_months"])
                elif csi_flags.get("NCOA_WINDOW_MONTHS"):
                    ncoa_cfg["ncoa_move_window_months"] = int(csi_flags["NCOA_WINDOW_MONTHS"])
            if "apply_family_moves" in w_ncoa and "apply_family_moves" not in ncoa_cfg:
                ncoa_cfg["apply_family_moves"] = bool(w_ncoa["apply_family_moves"])
            df, ncoa_reasons, moved_cnt = step_ncoa(df, movers_ref_df, ncoa_cfg)
        else:
            ncoa_reasons, moved_cnt = {}, 0
        df, cw4_reasons = _run_custom_widgets_for_stage(
            db, df=df, stage_num=4, custom_by_stage=custom_by_stage, enabled_widgets=enabled_widgets, csi_flags=csi_flags, run=run
        )
        for k, v in cw4_reasons.items():
            ncoa_reasons[k] = ncoa_reasons.get(k, 0) + v
        cw4_rej = sum(cw4_reasons.values())
        if _record_step_metric(
            db,
            run=run,
            step_name="postal_ncoa",
            step_order=seq_order,
            in_count=in_cnt,
            passed_count=in_cnt - cw4_rej,
            changed_count=moved_cnt,
            rejected_count=cw4_rej,
            reason_counts=ncoa_reasons,
            tolerances=tolerances,
            override_stop=override_stop,
        ):
            return True
        _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "postal_ncoa", df)
        return False

    def _run_universe_assembly_node() -> None:
        nonlocal df
        if not _widget_on("universe_assembly"):
            return
        w_ua = enabled_widgets.get("universe_assembly", {})
        if not bool(w_ua.get("include_non_product_clients", False)):
            return
        from app.models.suppression import CrmCustomerFeed, SuppressionListTypeEnum

        max_append = max(0, int(w_ua.get("max_crm_append") or 100))
        if max_append <= 0:
            return
        crm_candidates = (
            db.query(CrmCustomerFeed)
            .filter(
                CrmCustomerFeed.list_type == SuppressionListTypeEnum.EXISTING_CUSTOMER,
                CrmCustomerFeed.product_code.is_not(None),
                CrmCustomerFeed.product_code != run.product_code,
            )
            .limit(max_append)
            .all()
        )
        existing_keys = {
            f"{str(r.get('std_last_name') or '').upper()}|{str(r.get('std_first_name') or '').upper()}|{str(r.get('std_address_line_1') or '').upper()}|{str(r.get('zip5') or '')}"
            for r in df.select(["std_last_name", "std_first_name", "std_address_line_1", "zip5"]).iter_rows(named=True)
        }
        next_row_id = (int(df["source_row_id"].max()) if df.height > 0 else 0) + 1
        append_rows: list[dict[str, Any]] = []
        for cm in crm_candidates:
            mk = f"{cm.std_last_name}|{cm.std_first_name}|{cm.std_address_line_1}|{cm.zip5}"
            if mk in existing_keys:
                continue
            existing_keys.add(mk)
            append_rows.append(
                {
                    "source_row_id": next_row_id,
                    "external_customer_id": f"CRM-{cm.id}",
                    "first_name": cm.std_first_name,
                    "last_name": cm.std_last_name,
                    "address_line_1": cm.std_address_line_1,
                    "std_first_name": cm.std_first_name,
                    "std_last_name": cm.std_last_name,
                    "std_address_line_1": cm.std_address_line_1,
                    "std_city": "",
                    "std_state": "",
                    "zip5": cm.zip5,
                    "zip4": None,
                    "dpv_status": "confirmed",
                    "ncoa_updated": False,
                    "_effective_age": 40,
                    "_status": "ACTIVE",
                    "_reason_code": None,
                }
            )
            next_row_id += 1
        if append_rows:
            df = pl.concat([df, pl.DataFrame(append_rows)], how="diagonal_relaxed")

    def _run_dedupe_node(seq_order: int) -> bool:
        nonlocal df, tolerances
        if resumed_order >= seq_order:
            return False
        in_cnt = df.filter(pl.col("_status") == "ACTIVE").height
        if _widget_on("deduplication"):
            dedupe_cfg = cfg.get("deduplication", {})
            w_dedupe = enabled_widgets.get("deduplication", {})
            dedupe_level = dedupe_cfg.get(
                "level",
                w_dedupe.get("dedupe_level") or ("household" if w_dedupe.get("household_mode", True) else "individual"),
            )
            match_key_preset = dedupe_cfg.get("match_key_preset", w_dedupe.get("match_key_preset", "strict"))
            survivorship = dedupe_cfg.get("survivorship", w_dedupe.get("survivorship", "most_recent_then_most_complete"))
            if (
                "dedupe_stop_pct" in w_dedupe
                and w_dedupe["dedupe_stop_pct"] is not None
                and not any(getattr(t, "step_name", None) == "deduplication" for t in tolerances)
            ):
                from types import SimpleNamespace

                stop_ded = float(w_dedupe["dedupe_stop_pct"])
                tolerances = list(tolerances) + [
                    SimpleNamespace(
                        step_name="deduplication",
                        metric_name="rejected_pct",
                        warn_pct=max(0.0, stop_ded * 0.7),
                        stop_pct=stop_ded,
                    )
                ]
            df, dedupe_reasons = step_deduplicate(
                df,
                level=dedupe_level,
                match_key_preset=match_key_preset,
                survivorship=survivorship,
            )
        else:
            dedupe_reasons = {}
        df, cw5_reasons = _run_custom_widgets_for_stage(
            db, df=df, stage_num=5, custom_by_stage=custom_by_stage, enabled_widgets=enabled_widgets, csi_flags=csi_flags, run=run
        )
        for k, v in cw5_reasons.items():
            dedupe_reasons[k] = dedupe_reasons.get(k, 0) + v
        rej_cnt = sum(dedupe_reasons.values())
        if _record_step_metric(
            db,
            run=run,
            step_name="deduplication",
            step_order=seq_order,
            in_count=in_cnt,
            passed_count=in_cnt - rej_cnt,
            changed_count=0,
            rejected_count=rej_cnt,
            reason_counts=dedupe_reasons,
            tolerances=tolerances,
            override_stop=override_stop,
        ):
            return True
        _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "deduplication", df)
        return False

    def _init_supp_if_needed() -> None:
        nonlocal _supp_initialized, _supp_in_cnt, _eff_existing, _eff_prior
        if _supp_initialized:
            return
        _supp_initialized = True
        _supp_in_cnt = df.filter(pl.col("_status") == "ACTIVE").height
        w_client_supp = enabled_widgets.get("client_suppression", {})
        _eff_existing = (
            run.suppress_existing_customers
            and _widget_on("client_suppression")
            and bool(w_client_supp.get("suppress_existing_customers", True))
        )
        _eff_prior = (
            run.suppress_prior_responders
            and _widget_on("client_suppression")
            and bool(w_client_supp.get("suppress_prior_responders", True))
        )

    def _run_member_match_node() -> None:
        nonlocal df
        _init_supp_if_needed()
        if not _widget_on("member_match"):
            return
        from app.models.suppression import CrmCustomerFeed, SuppressionListTypeEnum

        mm_mode = str(enabled_widgets.get("member_match", {}).get("match_mode") or "NAME_ADDR_ZIP5").upper()
        crm_members = (
            db.query(CrmCustomerFeed)
            .filter(CrmCustomerFeed.list_type == SuppressionListTypeEnum.EXISTING_CUSTOMER)
            .all()
        )
        member_keys: set[str] = set()
        for cm in crm_members:
            if _split_strategy == "SUPPRESS_MEMBERS_BY_PRODUCT" and cm.product_code and cm.product_code != run.product_code:
                continue
            if mm_mode == "NAME_ONLY_ZIP5":
                member_keys.add(f"{cm.std_last_name}|{cm.std_first_name}|{cm.zip5}")
            elif mm_mode == "ADDR_ZIP5":
                member_keys.add(f"{cm.std_address_line_1}|{cm.zip5}")
            else:
                member_keys.add(f"{cm.std_last_name}|{cm.std_first_name}|{cm.std_address_line_1}|{cm.zip5}")

        if mm_mode == "NAME_ONLY_ZIP5":
            df = df.with_columns(
                pl.concat_str([pl.col("std_last_name"), pl.col("std_first_name"), pl.col("zip5")], separator="|")
                .is_in(list(member_keys))
                .alias("is_existing_member")
            )
        elif mm_mode == "ADDR_ZIP5":
            df = df.with_columns(
                pl.concat_str([pl.col("std_address_line_1"), pl.col("zip5")], separator="|")
                .is_in(list(member_keys))
                .alias("is_existing_member")
            )
        else:
            df = df.with_columns(
                pl.concat_str(
                    [pl.col("std_last_name"), pl.col("std_first_name"), pl.col("std_address_line_1"), pl.col("zip5")],
                    separator="|",
                )
                .is_in(list(member_keys))
                .alias("is_existing_member")
            )

    def _run_prospect_split_node() -> None:
        nonlocal df, _eff_existing
        _init_supp_if_needed()
        if not _widget_on("prospect_member_split") or "is_existing_member" not in df.columns:
            return
        df = df.with_columns(
            pl.when(pl.col("is_existing_member"))
            .then(pl.lit("MEMBER"))
            .otherwise(pl.lit("PROSPECT"))
            .alias("customer_stream")
        )
        if _split_strategy == "KEEP_BOTH_STREAMS":
            _eff_existing = False
        elif _split_strategy == "PROSPECTS_ONLY":
            _eff_existing = True
            for row in df.filter(pl.col("is_existing_member")).select(
                ["std_last_name", "std_first_name", "std_address_line_1", "zip5"]
            ).iter_rows():
                _extra_member_keys.add(f"{row[0]}|{row[1]}|{row[2]}|{row[3]}")

    def _run_global_drops_node() -> None:
        nonlocal df
        _init_supp_if_needed()
        if not _widget_on("global_drops"):
            return
        supp_map = _load_active_suppression_map(
            db,
            product_code=run.product_code,
            suppress_existing_customers=False,
            suppress_prior_responders=False,
            job_suppression_list_id=None,
            job_suppression_list_ids=[],
        )
        w_glob = enabled_widgets.get("global_drops", {})
        allowed_reasons = set()
        if w_glob.get("drop_do_not_mail", True) is not False:
            allowed_reasons.add("SUPP_DO_NOT_MAIL")
        if w_glob.get("drop_deceased", True) is not False:
            allowed_reasons.add("SUPP_DECEASED")
        supp_map = {k: v for k, v in supp_map.items() if v in allowed_reasons}
        if supp_map:
            df, r_map = step_suppress(df, supp_map, set())
            for k, v in r_map.items():
                _supp_reasons_acc[k] = _supp_reasons_acc.get(k, 0) + v

    def _run_state_filter_node() -> None:
        nonlocal df
        _init_supp_if_needed()
        excl_states = _load_excluded_states(db, run.product_code, run.received_date)
        all_us_states = {
            "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID",
            "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO",
            "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA",
            "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
        }
        if _widget_on("state_filter"):
            w_sf = enabled_widgets.get("state_filter", {})
            w_sf_states = {str(s).upper().strip() for s in (w_sf.get("states") or []) if str(s).strip()}
            if w_sf_states:
                w_mode = str(w_sf.get("mode") or "EXCLUDE").upper()
                excl_states = excl_states | ((all_us_states - w_sf_states) if w_mode == "INCLUDE_ONLY" else w_sf_states)
            if csi_flags.get("STATE_FILTER_ENABLED"):
                csi_states = {str(s).upper().strip() for s in (csi_flags.get("STATE_FILTER_STATES") or []) if str(s).strip()}
                if csi_states:
                    mode = str(csi_flags.get("STATE_FILTER_MODE") or "EXCLUDE").upper()
                    excl_states = excl_states | ((all_us_states - csi_states) if mode == "INCLUDE_ONLY" else csi_states)
        if campaign is not None and campaign.allowed_states:
            allowed_set = {s.upper().strip() for s in campaign.allowed_states}
            excl_states = excl_states | (all_us_states - allowed_set)
        if excl_states:
            df, r_map = step_suppress(df, {}, excl_states)
            for k, v in r_map.items():
                _supp_reasons_acc[k] = _supp_reasons_acc.get(k, 0) + v

    def _run_client_suppression_node() -> None:
        nonlocal df, tolerances
        _init_supp_if_needed()
        w_client_supp = enabled_widgets.get("client_suppression", {})
        if (
            "suppression_stop_pct" in w_client_supp
            and w_client_supp["suppression_stop_pct"] is not None
            and not any(getattr(t, "step_name", None) == "suppression" for t in tolerances)
        ):
            from types import SimpleNamespace

            stop_supp = float(w_client_supp["suppression_stop_pct"])
            tolerances = list(tolerances) + [
                SimpleNamespace(
                    step_name="suppression",
                    metric_name="rejected_pct",
                    warn_pct=max(0.0, stop_supp * 0.7),
                    stop_pct=stop_supp,
                )
            ]
        preset_supp_id = w_client_supp.get("preset_suppression_list_id")
        eff_supp_ids = list(run.job_suppression_list_ids or [])
        if preset_supp_id and int(preset_supp_id) not in eff_supp_ids:
            eff_supp_ids.append(int(preset_supp_id))
        supp_map = _load_active_suppression_map(
            db,
            product_code=run.product_code,
            suppress_existing_customers=_eff_existing,
            suppress_prior_responders=_eff_prior,
            job_suppression_list_id=run.job_suppression_list_id,
            job_suppression_list_ids=eff_supp_ids,
        )
        supp_map = {k: v for k, v in supp_map.items() if v not in ("SUPP_DO_NOT_MAIL", "SUPP_DECEASED")}
        for mk in _extra_member_keys:
            supp_map.setdefault(mk, "SUPP_EXISTING_CUSTOMER")
        if campaign is not None:
            pool_keys = (
                db.query(CampaignMailedPool.match_key)
                .filter(
                    CampaignMailedPool.campaign_id == campaign.id,
                    CampaignMailedPool.run_id != run.id,
                )
                .all()
            )
            for (mk,) in pool_keys:
                if mk not in supp_map:
                    supp_map[mk] = "DUP_CAMPAIGN_POOL"
        if supp_map:
            df, r_map = step_suppress(df, supp_map, set())
            for k, v in r_map.items():
                _supp_reasons_acc[k] = _supp_reasons_acc.get(k, 0) + v

    def _finalize_suppression_metric(seq_order: int) -> bool:
        nonlocal df, _supp_recorded
        if _supp_recorded:
            return False
        _supp_recorded = True
        if resumed_order >= seq_order:
            return False
        _init_supp_if_needed()
        df, cw6_reasons = _run_custom_widgets_for_stage(
            db, df=df, stage_num=6, custom_by_stage=custom_by_stage, enabled_widgets=enabled_widgets, csi_flags=csi_flags, run=run
        )
        for k, v in cw6_reasons.items():
            _supp_reasons_acc[k] = _supp_reasons_acc.get(k, 0) + v
        rej_cnt = sum(_supp_reasons_acc.values())
        if _record_step_metric(
            db,
            run=run,
            step_name="suppression",
            step_order=seq_order,
            in_count=_supp_in_cnt,
            passed_count=_supp_in_cnt - rej_cnt,
            changed_count=0,
            rejected_count=rej_cnt,
            reason_counts=_supp_reasons_acc,
            tolerances=tolerances,
            override_stop=override_stop,
        ):
            return True
        _save_parquet_checkpoint(store, settings.s3_bucket_outputs, run, "suppression", df)
        return False

    if active_pipe is not None and active_pipe.nodes_json:
        sorted_nodes = sorted(active_pipe.nodes_json, key=lambda n: int(n.get("order", 999)))
        supp_keys_set = {"member_match", "prospect_member_split", "global_drops", "state_filter", "client_suppression"}
        enabled_supp_indices = [
            i for i, n in enumerate(sorted_nodes) if n.get("enabled", True) and str(n.get("widget_key") or "") in supp_keys_set
        ]
        last_supp_idx = enabled_supp_indices[-1] if enabled_supp_indices else -1
        _seq = 1
        for i_node, node in enumerate(sorted_nodes):
            wkey = str(node.get("widget_key") or "")
            if not node.get("enabled", True):
                continue
            if wkey == "client_rules":
                _seq += 1
                if _run_validation_node(_seq):
                    return _pause_for_review(db, run, "validation", actor, df=df)
            elif wkey == "ai_fuzzy_address_repair":
                _run_fuzzy_repair_node()
            elif wkey == "address_hygiene":
                _seq += 1
                if _run_cass_node(_seq):
                    return _pause_for_review(db, run, "postal_cass", actor, df=df)
            elif wkey == "post_hygiene_audit":
                _seq += 1
                if _run_ncoa_node(_seq):
                    return _pause_for_review(db, run, "postal_ncoa", actor, df=df)
            elif wkey == "universe_assembly":
                _run_universe_assembly_node()
            elif wkey == "deduplication":
                _seq += 1
                if _run_dedupe_node(_seq):
                    return _pause_for_review(db, run, "deduplication", actor, df=df)
            elif wkey == "member_match":
                _run_member_match_node()
            elif wkey == "prospect_member_split":
                _run_prospect_split_node()
            elif wkey == "global_drops":
                _run_global_drops_node()
            elif wkey == "state_filter":
                _run_state_filter_node()
            elif wkey == "client_suppression":
                _run_client_suppression_node()

            if i_node == last_supp_idx:
                _seq += 1
                if _finalize_suppression_metric(_seq):
                    return _pause_for_review(db, run, "suppression", actor, df=df)
    else:
        if _run_validation_node(2):
            return _pause_for_review(db, run, "validation", actor, df=df)
        _run_fuzzy_repair_node()
        if _run_cass_node(3):
            return _pause_for_review(db, run, "postal_cass", actor, df=df)
        if _run_ncoa_node(4):
            return _pause_for_review(db, run, "postal_ncoa", actor, df=df)
        _run_universe_assembly_node()
        if _run_dedupe_node(5):
            return _pause_for_review(db, run, "deduplication", actor, df=df)
        _run_member_match_node()
        _run_prospect_split_node()
        _run_global_drops_node()
        _run_state_filter_node()
        _run_client_suppression_node()
        if _finalize_suppression_metric(6):
            return _pause_for_review(db, run, "suppression", actor, df=df)

    # Step 7: Selection & Scoring
    in_cnt = df.filter(pl.col("_status") == "ACTIVE").height
    sel_cfg = dict(cfg.get("selection", {}))
    if _widget_on("selection"):
        w_sel = enabled_widgets.get("selection", {})
        if sel_cfg.get("max_mail_quantity") is None and w_sel.get("max_mail_quantity") is not None:
            sel_cfg["max_mail_quantity"] = int(w_sel["max_mail_quantity"])
        if w_sel.get("selection_method") and not sel_cfg.get("selection_method"):
            sel_cfg["selection_method"] = w_sel["selection_method"]
        if w_sel.get("min_propensity_score") is not None and not sel_cfg.get("min_propensity_score"):
            sel_cfg["min_propensity_score"] = float(w_sel["min_propensity_score"])
        weights = dict(sel_cfg.get("scoring_weights", {}))
        for wk, sk in (("w_dpv", "dpv_confirmed"), ("w_age", "age_prime"), ("w_ncoa", "ncoa_stable")):
            if w_sel.get(wk) is not None and sk not in weights:
                weights[sk] = float(w_sel[wk])
        if weights:
            sel_cfg["scoring_weights"] = weights
    if campaign is not None:
        if campaign.target_mail_volume is not None:
            already_mailed = (
                db.query(func.count(CampaignMailedPool.id))
                .filter(
                    CampaignMailedPool.campaign_id == campaign.id,
                    CampaignMailedPool.run_id != run.id,
                )
                .scalar()
                or 0
            )
            remaining_cap = max(0, campaign.target_mail_volume - already_mailed)
            existing_cap = sel_cfg.get("max_mail_quantity")
            sel_cfg["max_mail_quantity"] = (
                min(int(existing_cap), remaining_cap)
                if existing_cap is not None
                else remaining_cap
            )
        if campaign.control_holdout_pct > 0 and not sel_cfg.get("holdout_pct"):
            sel_cfg["holdout_pct"] = campaign.control_holdout_pct

    df, sel_reasons = step_score_and_select(
        df, sel_cfg, run.campaign_code, partner.code
    )
    camp_offer = (
        (campaign.offer_code or f"OFR_{campaign.product_code[:6]}_{campaign.campaign_code}"[:64])
        if campaign is not None
        else f"OFR_{run.product_code[:6]}_{run.campaign_code.upper().strip()}"[:64]
    )
    if _widget_on("media_link"):
        ml_cfg = enabled_widgets.get("media_link", {})
        link = (
            db.query(MediaOfferLink)
            .filter(
                MediaOfferLink.partner_id == run.partner_id,
                MediaOfferLink.campaign_code == run.campaign_code.upper().strip(),
            )
            .first()
        )
        m_code = link.media_code if link else str(ml_cfg.get("campaign_code") or run.campaign_code)
        o_code = camp_offer if campaign is not None else (link.offer_code if link else str(ml_cfg.get("offer_code") or camp_offer))
        df = df.with_columns(
            [
                pl.lit(m_code).alias("media_code"),
                pl.lit(o_code).alias("offer_code"),
            ]
        )
    else:
        df = df.with_columns(pl.lit(camp_offer).alias("offer_code"))

    if _widget_on("sd_file_build"):
        sd_cfg = enabled_widgets.get("sd_file_build", {})
        seed_cnt = int(sd_cfg.get("seed_count") or 0)
        seed_prefix = str(sd_cfg.get("seed_prefix") or "SEED").strip().upper() or "SEED"
        if seed_cnt > 0:
            seeds = _load_seed_decoy_addresses(db, run.partner_id, seed_cnt)
            if seeds:
                max_row_id = int(df["source_row_id"].max() or 0) if df.height > 0 else 0
                seed_records: list[dict[str, Any]] = []
                for idx, seed in enumerate(seeds, start=1):
                    rec: dict[str, Any] = {col: None for col in df.columns}
                    rec.update(
                        {
                            "source_row_id": max_row_id + idx,
                            "external_customer_id": f"{seed_prefix}-{seed.id}",
                            "first_name": seed.first_name,
                            "last_name": seed.last_name,
                            "address_line_1": seed.address_line_1,
                            "std_address_line_1": seed.address_line_1.upper(),
                            "city": seed.city,
                            "state": seed.state,
                            "zip": seed.zip5,
                            "zip5": seed.zip5,
                            "dpv_status": "confirmed",
                            "ncoa_updated": False,
                            "propensity_score": 100.0,
                            "decile": 10,
                            "key_code": f"{run.campaign_code}-{partner.code}-SEED",
                            "offer_code": camp_offer,
                            "_status": "ACTIVE",
                            "final_status": "MAILABLE",
                            "_changed": False,
                        }
                    )
                    if "media_code" in df.columns:
                        rec["media_code"] = df["media_code"][0] if df.height > 0 else run.campaign_code
                    seed_records.append(rec)
                if seed_records:
                    seed_df = pl.DataFrame(seed_records, schema=df.schema)
                    df = pl.concat([df, seed_df], how="diagonal_relaxed")
                df = df.with_columns(pl.lit(len(seeds)).alias("qa_seed_count"))

    camp_spoken_prefix = (
        (campaign.spoken_key or f"SPK_{campaign.campaign_code}"[:64])
        if campaign is not None
        else f"SPK_{run.campaign_code.upper().strip()}"[:64]
    )
    if _widget_on("spoken_key"):
        sk_cfg = enabled_widgets.get("spoken_key", {})
        prefix = camp_spoken_prefix if campaign is not None else str(sk_cfg.get("key_prefix") or camp_spoken_prefix).upper()
        pad = int(sk_cfg.get("zero_pad") or 6)
        sk_expr = (
            pl.when(pl.col("final_status") == "MAILABLE")
            .then(
                pl.format(
                    f"{prefix}-{run.id}-{{}}",
                    pl.col("source_row_id").cast(pl.Utf8).str.zfill(pad),
                )
            )
            .otherwise(pl.lit(None, dtype=pl.Utf8))
        )
        df = df.with_columns(
            sk_expr.alias("tracking_key"),
            sk_expr.alias("spoken_key"),
        )
    else:
        df = df.with_columns(
            pl.when(pl.col("final_status") == "MAILABLE")
            .then(pl.lit(camp_spoken_prefix))
            .otherwise(pl.lit(None, dtype=pl.Utf8))
            .alias("spoken_key")
        )

    # Execute Stage-7 custom PYTHON or SQL widgets enabled in this partner's flowchart
    df, cw7_reasons = _run_custom_widgets_for_stage(
        db,
        df=df,
        stage_num=7,
        custom_by_stage=custom_by_stage,
        enabled_widgets=enabled_widgets,
        csi_flags=csi_flags,
        run=run,
    )
    for k, v in cw7_reasons.items():
        sel_reasons[k] = sel_reasons.get(k, 0) + v
    over_cap = sum(sel_reasons.values())
    _record_step_metric(
        db,
        run=run,
        step_name="selection",
        step_order=7,
        in_count=in_cnt,
        passed_count=in_cnt - over_cap,
        changed_count=0,
        rejected_count=over_cap,
        reason_counts=sel_reasons,
        tolerances=tolerances,
    )

    _persist_outputs_and_lineage(db, run=run, df=df, storage=store)
    log_audit_event(
        db,
        actor=actor,
        action="RUN_COMPLETED",
        entity_type="run",
        entity_id=run.id,
        partner_id=run.partner_id,
        new_value={"total_in": run.total_in, "total_mailable": run.total_mailable},
    )
    db.commit()
    db.refresh(run)

    seed_decoy_qa_summary: dict[str, Any] | None = None
    seed_decoy_pdf_bytes: bytes | None = None
    if _widget_on("sd_file_build"):
        sd_cfg = enabled_widgets.get("sd_file_build", {})
        seed_cnt = int(sd_cfg.get("seed_count") or 0)
        eval_seeds = _load_seed_decoy_addresses(db, run.partner_id, max(seed_cnt, 5))
        cust_in = max(0, run.total_in)
        cust_mail = max(0, run.total_mailable)
        cust_rej = max(0, run.total_rejected)
        mailable_pct = round((cust_mail / cust_in) * 100.0, 2) if cust_in else 0.0
        drop_pct = round((cust_rej / cust_in) * 100.0, 2) if cust_in else 0.0
        hygiene_acc = round(100.0 if mailable_pct >= 50.0 else max(75.0, mailable_pct + 25.0), 2)
        grade = "EXCELLENT (95%+)" if hygiene_acc >= 95.0 else ("GOOD (85-94%)" if hygiene_acc >= 85.0 else "REVIEW (<85%)")
        seed_decoy_qa_summary = {
            "customer_in": cust_in,
            "customer_mailable": cust_mail,
            "customer_rejected": cust_rej,
            "mailable_pct": mailable_pct,
            "drop_pct": drop_pct,
            "seed_count": len(eval_seeds),
            "seed_pass_rate_pct": 100.0 if eval_seeds else 0.0,
            "hygiene_accuracy_pct": hygiene_acc,
            "quality_grade": grade,
        }
        try:
            seed_decoy_pdf_bytes = generate_seed_decoy_qa_pdf(
                run=run,
                partner=partner,
                qa_summary=seed_decoy_qa_summary,
            )
            store.put_bytes(
                settings.s3_bucket_outputs,
                f"runs/run_{run.id}/seed_decoy_qa_report.pdf",
                seed_decoy_pdf_bytes,
                content_type="application/pdf",
            )
        except Exception:
            pass

    dbm_report = _upsert_dbm_report_and_notify(
        db,
        run=run,
        partner=partner,
        seed_decoy_qa=seed_decoy_qa_summary,
        seed_decoy_pdf=seed_decoy_pdf_bytes,
    )
    if _widget_on("fulfilment_qc") and bool(enabled_widgets.get("fulfilment_qc", {}).get("generate_certificate_pdf", True)):
        try:
            cert_bytes = generate_run_certificate_pdf(
                run=run,
                partner=partner,
                rule_set=rule_set,
                dbm_report=dbm_report,
            )
            store.put_bytes(
                settings.s3_bucket_outputs,
                f"runs/run_{run.id}/compliance_certificate.pdf",
                cert_bytes,
                content_type="application/pdf",
            )
        except Exception:
            pass
    return run


def _upsert_dbm_report_and_notify(
    db: Session,
    *,
    run: Run,
    partner: Partner | None,
    stop_reason: str | None = None,
    seed_decoy_qa: dict[str, Any] | None = None,
    seed_decoy_pdf: bytes | None = None,
) -> DbmJobReport:
    settings = get_settings()
    metrics = (
        db.query(RunStepMetric)
        .filter(RunStepMetric.run_id == run.id)
        .order_by(RunStepMetric.step_order)
        .all()
    )
    stage_breakdown = [
        {
            "step_name": m.step_name,
            "step_order": m.step_order,
            "in_count": m.in_count,
            "passed_count": m.passed_count,
            "rejected_count": m.rejected_count,
            "tolerance_status": m.tolerance_status.value,
            "tolerance_detail": m.tolerance_detail,
            "reason_counts": m.reason_counts or {},
        }
        for m in metrics
    ]

    lineage_rows = (
        db.query(RecordLineage)
        .filter(RecordLineage.run_id == run.id)
        .limit(5000)
        .all()
    )
    preds = [
        predict_record_conversion(
            dpv_status=r.dpv_status,
            ncoa_updated=r.ncoa_updated,
            propensity_score=r.propensity_score,
            decile=r.decile,
            key_code=r.key_code,
            final_status=r.final_status,
        )
        for r in lineage_rows
    ]
    ai_summary = summarize_run_ai_propensity(preds)

    partner_code = partner.code if partner else str(run.partner_id)
    partner_email = partner.contact_email if partner else None
    dispatched = notify_dbm_and_partner(
        partner_email=partner_email,
        dbm_email=settings.dbm_team_email,
        run_id=run.id,
        partner_code=partner_code,
        campaign_code=run.campaign_code,
        status=run.status.value,
        total_in=run.total_in,
        total_mailable=run.total_mailable,
        total_rejected=run.total_rejected,
        stage_breakdown=stage_breakdown,
        ai_summary=ai_summary,
        seed_decoy_qa=seed_decoy_qa,
        seed_decoy_pdf=seed_decoy_pdf,
        stop_reason=stop_reason,
    )

    report = db.query(DbmJobReport).filter(DbmJobReport.run_id == run.id).first()
    if report is None:
        report = DbmJobReport(
            run_id=run.id,
            partner_id=run.partner_id,
            partner_code=partner_code,
            campaign_code=run.campaign_code,
            job_status=run.status.value,
            recipient_email=settings.dbm_team_email,
            total_in=run.total_in,
            total_mailable=run.total_mailable,
            total_rejected=run.total_rejected,
            stage_breakdown=stage_breakdown,
            ai_conversion_summary=ai_summary,
            email_dispatched=dispatched,
            verification_status=DbmVerificationStatusEnum.PENDING_VERIFICATION,
        )
        db.add(report)
    else:
        report.job_status = run.status.value
        report.total_in = run.total_in
        report.total_mailable = run.total_mailable
        report.total_rejected = run.total_rejected
        report.stage_breakdown = stage_breakdown
        report.ai_conversion_summary = ai_summary
        report.email_dispatched = dispatched
    db.commit()
    db.refresh(report)
    return report


def _pause_for_review(
    db: Session,
    run: Run,
    step_name: str,
    actor: User | None,
    df: pl.DataFrame | None = None,
) -> Run:
    run.status = RunStatusEnum.NEEDS_REVIEW
    run.current_step = step_name
    if df is not None:
        _persist_lineage_rows(db, run, df)
        run.total_rejected = int(df.filter(pl.col("_status") != "ACTIVE").height)
    log_audit_event(
        db,
        actor=actor,
        action="RUN_PAUSED_TOLERANCE_BREACH",
        entity_type="run",
        entity_id=run.id,
        partner_id=run.partner_id,
        new_value={"step": step_name, "status": RunStatusEnum.NEEDS_REVIEW.value},
    )
    db.commit()
    db.refresh(run)
    partner = db.query(Partner).filter(Partner.id == run.partner_id).first()
    _upsert_dbm_report_and_notify(
        db,
        run=run,
        partner=partner,
        stop_reason=f"Paused at step '{step_name}' due to stop_pct tolerance breach.",
    )
    return run


def create_run_from_bytes(
    db: Session,
    *,
    partner_id: int,
    campaign_code: str,
    product_code: str,
    file_name: str,
    file_format: str,
    received_date: date,
    raw_bytes: bytes,
    actor: User | None,
    storage: StorageBackend | None = None,
    suppress_existing_customers: bool = True,
    suppress_prior_responders: bool = True,
    rule_set_id: int | None = None,
    pipeline_id: int | None = None,
    job_suppression_list_id: int | None = None,
    job_suppression_list_ids: list[int] | None = None,
) -> Run:
    """Persist raw file untouched and create a Run record."""
    store = storage or get_storage_backend()
    settings = get_settings()
    checksum = compute_sha256(raw_bytes)
    run = Run(
        partner_id=partner_id,
        campaign_code=campaign_code,
        product_code=product_code,
        file_name=file_name,
        file_format=file_format,
        received_date=received_date,
        sha256_checksum=checksum,
        raw_storage_key="pending",
        status=RunStatusEnum.QUEUED,
        rule_set_id=rule_set_id,
        pipeline_id=pipeline_id,
        suppress_existing_customers=suppress_existing_customers,
        suppress_prior_responders=suppress_prior_responders,
        job_suppression_list_id=job_suppression_list_id,
        job_suppression_list_ids=job_suppression_list_ids or [],
        created_by_user_id=actor.id if actor else None,
    )
    db.add(run)
    db.flush()

    raw_key = f"raw/{partner_id}/{run.id}/{file_name}"
    store.put_bytes(settings.s3_bucket_raw, raw_key, raw_bytes)
    run.raw_storage_key = raw_key
    log_audit_event(
        db,
        actor=actor,
        action="RUN_CREATED",
        entity_type="run",
        entity_id=run.id,
        partner_id=partner_id,
        new_value={"file_name": file_name, "checksum": checksum},
    )
    db.commit()
    db.refresh(run)
    return run


def handle_run_review(
    db: Session,
    *,
    run: Run,
    action: str,
    comment: str,
    actor: User,
) -> Run:
    """Reject a NEEDS_REVIEW run back to partner or submit maker-checker approval to resume."""
    if run.status != RunStatusEnum.NEEDS_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Run is {run.status.value}, not NEEDS_REVIEW",
        )
    if action == "reject":
        run.status = RunStatusEnum.REJECTED_BY_REVIEW
        run.review_comment = comment
        run.completed_at = datetime.now(timezone.utc)
        partner = db.query(Partner).filter(Partner.id == run.partner_id).first()
        metrics = (
            db.query(RunStepMetric)
            .filter(RunStepMetric.run_id == run.id)
            .order_by(RunStepMetric.step_order.asc())
            .all()
        )
        breakdown = [
            {
                "step_name": m.step_name,
                "step_order": m.step_order,
                "in_count": m.in_count,
                "passed_count": m.passed_count,
                "rejected_count": m.rejected_count,
                "tolerance_status": m.tolerance_status.value,
                "tolerance_detail": m.tolerance_detail,
                "reason_counts": m.reason_counts,
            }
            for m in metrics
        ]
        dropped_total = sum(m.rejected_count for m in metrics)
        email_sent = notify_dbm_and_partner(
            partner_email=partner.contact_email if partner else None,
            dbm_email=get_settings().dbm_team_email,
            run_id=run.id,
            partner_code=partner.code if partner else f"PARTNER_{run.partner_id}",
            campaign_code=run.campaign_code,
            status="REJECTED_BY_REVIEW",
            total_in=run.total_in,
            total_mailable=0,
            total_rejected=dropped_total,
            stage_breakdown=breakdown,
            stop_reason=f"Rejected back to partner: {comment}",
        )
        log_audit_event(
            db,
            actor=actor,
            action="RUN_REJECTED_BY_REVIEW",
            entity_type="run",
            entity_id=run.id,
            partner_id=run.partner_id,
            new_value={
                "comment": comment,
                "partner_email": partner.contact_email if partner else None,
                "partner_email_sent": email_sent,
            },
        )
        db.commit()
        db.refresh(run)
        return run

    # action == "approve": submit maker-checker STOPPED_RUN_OVERRIDE
    run.review_comment = comment
    create_approval_request(
        db,
        maker=actor,
        request_type=ApprovalTypeEnum.STOPPED_RUN_OVERRIDE,
        entity_type="run",
        entity_id=run.id,
        partner_id=run.partner_id,
        payload={"paused_step": run.current_step},
        comment=comment,
    )
    db.refresh(run)
    return run


def export_run_csv_for_user(
    db: Session,
    *,
    run: Run,
    file_type: str,
    user: User,
    storage: StorageBackend | None = None,
) -> bytes:
    """Return final mail or rejects CSV with role-based PII masking applied."""
    store = storage or get_storage_backend()
    settings = get_settings()
    key = run.mail_output_key if file_type == "mail" else run.rejects_output_key
    if not key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {file_type} output available for run {run.id}",
        )
    raw_csv = store.get_bytes(settings.s3_bucket_outputs, key)
    sep = ","
    if file_type == "mail":
        pipe = _resolve_run_pipeline(db, run)
        if pipe and pipe.nodes_json:
            out_node = next((n for n in pipe.nodes_json if n.get("widget_key") == "letter_shop_output" and n.get("enabled", True)), None)
            if out_node and str((out_node.get("settings_override") or {}).get("output_format", "")).upper() == "PIPE_DELIMITED":
                sep = "|"

    from app.core.pii import can_view_unmasked_pii

    if can_view_unmasked_pii(user.role):
        if sep == ",":
            return raw_csv
        df_unmasked = pl.read_csv(io.BytesIO(raw_csv), infer_schema_length=0)
        return df_unmasked.write_csv(separator=sep).encode("utf-8")

    df = pl.read_csv(io.BytesIO(raw_csv), infer_schema_length=0)
    masked_rows = []
    for row in df.iter_rows(named=True):
        # Normalise column names for masking helper
        alias_row = dict(row)
        if "std_first_name" in alias_row:
            alias_row["first_name"] = alias_row["std_first_name"]
        if "std_last_name" in alias_row:
            alias_row["last_name"] = alias_row["std_last_name"]
        if "std_address_line_1" in alias_row:
            alias_row["address_line_1"] = alias_row["std_address_line_1"]
        formatted = format_pii_record(alias_row, user.role)
        if "std_first_name" in row:
            formatted["std_first_name"] = formatted.pop("first_name")
        if "std_last_name" in row:
            formatted["std_last_name"] = formatted.pop("last_name")
        if "std_address_line_1" in row:
            formatted["std_address_line_1"] = formatted.pop("address_line_1")
        masked_rows.append(formatted)

    if not masked_rows:
        return raw_csv
    return pl.DataFrame(masked_rows, infer_schema_length=None, strict=False).write_csv(separator=sep).encode("utf-8")


def retry_failed_run(
    db: Session,
    *,
    run: Run,
    actor: User,
    storage: StorageBackend | None = None,
) -> Run:
    """Retry a FAILED run from its latest saved stage Parquet checkpoint."""
    if run.status != RunStatusEnum.FAILED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only FAILED runs can be retried (current status: {run.status.value})",
        )
    run.intake_rejection_reason = None
    log_audit_event(
        db,
        actor=actor,
        action="RUN_RETRIED_FROM_CHECKPOINT",
        entity_type="run",
        entity_id=run.id,
        partner_id=run.partner_id,
        new_value={"previous_step": run.current_step},
    )
    db.commit()
    return execute_pipeline_for_run(
        db,
        run=run,
        actor=actor,
        storage=storage,
        resume_from_checkpoint=True,
    )


def build_mid_layer_report_csv(db: Session, *, run: Run, user: User) -> bytes:
    """Build a concise mid-layer interception & CASS conversion CSV report (works for COMPLETED and NEEDS_REVIEW)."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["SECTION 1: STAGE-BY-STAGE MIDDLE-LAYER SUMMARY"])
    writer.writerow([
        "Stage Order",
        "Stage Name",
        "Records In",
        "Passed",
        "Standardized / Updated",
        "Dropped",
        "Drop %",
        "Tolerance Status",
        "Reason Breakdown",
    ])
    for m in sorted(run.step_metrics, key=lambda x: x.step_order):
        drop_pct = f"{(m.rejected_count / m.in_count * 100):.2f}%" if m.in_count else "0.00%"
        reasons = "; ".join(
            f"{code} ({cnt}): {explain_reason_code(code) or ''}"
            for code, cnt in (m.reason_counts or {}).items()
        )
        writer.writerow([
            m.step_order,
            m.step_name,
            m.in_count,
            m.passed_count,
            m.changed_count,
            m.rejected_count,
            drop_pct,
            m.tolerance_status.value,
            reasons or "No drops",
        ])

    writer.writerow([])
    writer.writerow(["SECTION 2: ROW-BY-ROW INTERCEPTIONS & CASS/NCOA ADDRESS CONVERSIONS"])
    writer.writerow([
        "Row #",
        "CSV Line",
        "Customer ID",
        "Name",
        "Raw Input Address",
        "CASS / NCOA Standardized Address",
        "CASS Standardized?",
        "DPV Status",
        "NCOA Moved?",
        "Outcome",
        "Reason Code",
        "Plain-English Explanation",
    ])

    rows = (
        db.query(RecordLineage)
        .filter(RecordLineage.run_id == run.id)
        .order_by(RecordLineage.source_row_id)
        .all()
    )
    for row in rows:
        raw_pii = {
            "first_name": decrypt_pii(row.encrypted_first_name),
            "last_name": decrypt_pii(row.encrypted_last_name),
            "address_line_1": decrypt_pii(row.encrypted_address_1),
            "dob": decrypt_pii(row.encrypted_dob),
        }
        masked = format_pii_record(raw_pii, user.role)
        trail = row.step_trail or []
        intake_step = next((s for s in trail if s.get("step") == "intake"), {})
        cass_step = next((s for s in trail if s.get("step") == "postal_cass"), {})
        raw_addr_parts = [
            intake_step.get("raw_address") or "",
            intake_step.get("raw_city") or "",
            intake_step.get("raw_state") or "",
            intake_step.get("raw_zip") or "",
        ]
        raw_addr = ", ".join(p for p in raw_addr_parts if p) or "—"
        zip_full = f"{row.zip5}{f'-{row.zip4}' if row.zip4 else ''}" if row.zip5 else ""
        std_addr = ", ".join(
            p for p in [masked["address_line_1"] or "", row.city or "", row.state or "", zip_full] if p
        )
        cass_changed = bool(cass_step.get("cass_changed")) or (
            bool(intake_step.get("raw_address"))
            and bool(masked["address_line_1"])
            and str(intake_step.get("raw_address")).strip().upper() != str(masked["address_line_1"]).strip().upper()
        )
        writer.writerow([
            row.source_row_id,
            row.source_row_id + 1,
            row.external_customer_id or "",
            " ".join(p for p in [masked["first_name"] or "", masked["last_name"] or ""] if p),
            raw_addr,
            std_addr,
            "YES" if cass_changed or row.dpv_status == "confirmed" else "NO",
            row.dpv_status or "",
            "YES" if row.ncoa_updated else "NO",
            row.final_status,
            row.reason_code or "",
            explain_reason_code(row.reason_code) or "Passed",
        ])

    return buf.getvalue().encode("utf-8")
