from types import SimpleNamespace
from typing import Any

import polars as pl
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.partner import Partner, PartnerLayout
from app.models.run import Run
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
from app.services.rules_service import DEFAULT_RULE_CONFIG, resolve_effective_rule_set
from app.services.run_service import (
    _load_active_address_ref_df,
    _load_active_movers_ref_df,
    _load_active_suppression_map,
    _load_excluded_states,
)
from app.services.storage import StorageBackend, get_storage_backend


def run_rules_sandbox(
    db: Session,
    *,
    run_id: int,
    draft_config: dict[str, Any] | None = None,
    draft_tolerances: list[dict[str, Any]] | None = None,
    storage: StorageBackend | None = None,
) -> dict[str, Any]:
    """Dry-run draft rules/tolerances against a past run without altering production outputs."""
    run = db.query(Run).options(joinedload(Run.step_metrics)).filter(Run.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    partner = db.query(Partner).filter(Partner.id == run.partner_id).first()
    layout = db.query(PartnerLayout).filter(PartnerLayout.id == run.layout_id).first()
    if partner is None or layout is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Run missing partner/layout")

    store = storage or get_storage_backend()
    settings = get_settings()
    raw_bytes = store.get_bytes(settings.s3_bucket_raw, run.raw_storage_key)

    base_rs = resolve_effective_rule_set(db, partner_id=run.partner_id, as_of_date=run.received_date)
    cfg = dict(base_rs.config if base_rs else DEFAULT_RULE_CONFIG)
    if draft_config:
        for k, v in draft_config.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k] = {**cfg[k], **v}
            else:
                cfg[k] = v

    if draft_tolerances is not None:
        tolerances = [SimpleNamespace(**t) for t in draft_tolerances]
    else:
        tolerances = base_rs.tolerances if base_rs else []

    try:
        df = step_intake_and_map(
            raw_bytes, run.file_format, layout.column_map, layout.mandatory_source_columns
        )
    except IntakeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{exc.code}: {exc.message}",
        ) from exc
    sandbox_steps: list[dict[str, Any]] = []
    would_pause = False

    def _eval(step_name: str, in_c: int, rej_c: int, reasons: dict[str, int]) -> None:
        nonlocal would_pause
        tol_status, tol_detail = evaluate_step_tolerance(step_name, in_c, rej_c, reasons, tolerances)
        if tol_status == "STOP":
            would_pause = True
        sandbox_steps.append(
            {
                "step_name": step_name,
                "in_count": in_c,
                "rejected_count": rej_c,
                "passed_count": in_c - rej_c,
                "tolerance_status": tol_status,
                "tolerance_detail": tol_detail,
                "reason_counts": reasons,
            }
        )

    # Validation
    in_c = df.filter(pl.col("_status") == "ACTIVE").height
    df, val_reasons = step_validate(df, cfg.get("validation", {}))
    _eval("validation", in_c, sum(val_reasons.values()), val_reasons)

    # CASS
    in_c = df.filter(pl.col("_status") == "ACTIVE").height
    df, cass_reasons, _ = step_standardise_and_cass(
        df, _load_active_address_ref_df(db), cfg.get("postal", {})
    )
    _eval("postal_cass", in_c, sum(cass_reasons.values()), cass_reasons)

    # NCOA
    in_c = df.filter(pl.col("_status") == "ACTIVE").height
    df, ncoa_reasons, _ = step_ncoa(df, _load_active_movers_ref_df(db), cfg.get("postal", {}))
    _eval("postal_ncoa", in_c, 0, ncoa_reasons)

    # Dedupe
    in_c = df.filter(pl.col("_status") == "ACTIVE").height
    dedupe_cfg = cfg.get("deduplication", {})
    df, dedupe_reasons = step_deduplicate(
        df,
        level=dedupe_cfg.get("level", "household"),
        match_key_preset=dedupe_cfg.get("match_key_preset", "strict"),
        survivorship=dedupe_cfg.get("survivorship", "most_recent_then_most_complete"),
    )
    _eval("deduplication", in_c, sum(dedupe_reasons.values()), dedupe_reasons)

    # Suppression
    in_c = df.filter(pl.col("_status") == "ACTIVE").height
    df, supp_reasons = step_suppress(
        df, _load_active_suppression_map(db), _load_excluded_states(db, run.product_code)
    )
    _eval("suppression", in_c, sum(supp_reasons.values()), supp_reasons)

    # Selection
    in_c = df.filter(pl.col("_status") == "ACTIVE").height
    df, sel_reasons = step_score_and_select(
        df, cfg.get("selection", {}), run.campaign_code, partner.code
    )
    _eval("selection", in_c, sum(sel_reasons.values()), sel_reasons)

    mailable_count = df.filter(pl.col("final_status") == "MAILABLE").height
    baseline_steps = [
        {
            "step_name": m.step_name,
            "in_count": m.in_count,
            "rejected_count": m.rejected_count,
            "passed_count": m.passed_count,
            "tolerance_status": m.tolerance_status.value,
        }
        for m in run.step_metrics
    ]

    return {
        "run_id": run.id,
        "baseline_mailable": run.total_mailable,
        "sandbox_mailable": mailable_count,
        "mailable_delta": mailable_count - run.total_mailable,
        "sandbox_would_pause": would_pause,
        "baseline_steps": baseline_steps,
        "sandbox_steps": sandbox_steps,
    }
