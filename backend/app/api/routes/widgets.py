import ast
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.user import RoleEnum, User
from app.models.widgets import (
    PartnerCsiFlag,
    PartnerPipeline,
    WidgetDefinition,
    WidgetExecutionModeEnum,
    WidgetStatusEnum,
)
from app.schemas.widgets import (
    CsiFlagsUpdateRequest,
    PartnerCsiFlagResponse,
    PartnerPipelineCreate,
    PartnerPipelineResponse,
    WidgetCodeValidateRequest,
    WidgetCodeValidateResponse,
    WidgetCreateRequest,
    WidgetResponse,
)
from app.services.audit_service import log_audit_event
from app.services.widget_service import seed_widgets_and_pipelines

router = APIRouter(prefix="/api/v1", tags=["widgets-and-pipelines"])


@router.get("/widgets", response_model=list[WidgetResponse])
def list_widgets(
    status_filter: WidgetStatusEnum | None = None,
    include_archived: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)),
) -> list[WidgetDefinition]:
    """List active (non-archived) widgets in the Widget Registry."""
    if db.query(WidgetDefinition).count() == 0:
        seed_widgets_and_pipelines(db)
    q = db.query(WidgetDefinition)
    if status_filter is not None:
        q = q.filter(WidgetDefinition.status == status_filter)
    elif not include_archived:
        q = q.filter(WidgetDefinition.status != WidgetStatusEnum.ARCHIVED)
    rows = q.order_by(WidgetDefinition.stage_number.asc(), WidgetDefinition.version.asc(), WidgetDefinition.id.asc()).all()
    deduped: dict[str, WidgetDefinition] = {}
    for w in rows:
        deduped[w.key] = w
    return sorted(deduped.values(), key=lambda x: (x.stage_number, x.id))


@router.post("/widgets", response_model=WidgetResponse, status_code=status.HTTP_201_CREATED)
def create_widget_draft(
    payload: WidgetCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> WidgetDefinition:
    """Create a new widget or new versioned DRAFT in the Widget Builder."""
    clean_key = payload.key.strip().lower().replace(" ", "_")
    max_ver = (
        db.query(func.max(WidgetDefinition.version))
        .filter(WidgetDefinition.key == clean_key)
        .scalar()
        or 0
    )
    w = WidgetDefinition(
        key=clean_key,
        name=payload.name.strip(),
        stage_number=payload.stage_number,
        stage_name=payload.stage_name.strip(),
        description=payload.description,
        inputs_summary=payload.inputs_summary,
        outputs_summary=payload.outputs_summary,
        data_owner=payload.data_owner,
        execution_mode=payload.execution_mode,
        settings_schema_json=payload.settings_schema_json,
        default_settings_json=payload.default_settings_json,
        custom_code=payload.custom_code,
        version=max_ver + 1,
        status=WidgetStatusEnum.DRAFT,
        is_active_default=payload.is_active_default,
        created_by_user_id=current_user.id,
    )
    db.add(w)
    db.flush()
    log_audit_event(
        db,
        actor=current_user,
        action="WIDGET_DRAFT_CREATED",
        entity_type="widget_definition",
        entity_id=w.id,
        new_value={"key": w.key, "version": w.version, "stage": w.stage_number, "execution_mode": w.execution_mode.value},
    )
    db.commit()
    db.refresh(w)
    return w


@router.delete("/widgets/{widget_id}", status_code=status.HTTP_200_OK)
def delete_custom_widget(
    widget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, object]:
    """Delete a custom-made widget (canonical built-in widgets are protected) and log snapshot to Versions & Archive."""
    from app.models.widgets import ArchivedVersionRecord
    from app.services.widget_service import CANONICAL_WIDGETS

    w = db.query(WidgetDefinition).filter(WidgetDefinition.id == widget_id).first()
    if w is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")
    canonical_keys = {cw["key"] for cw in CANONICAL_WIDGETS}
    if w.key in canonical_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Canonical built-in widgets cannot be deleted")

    snap = {"key": w.key, "stage_number": w.stage_number, "execution_mode": w.execution_mode.value, "custom_code": w.custom_code}
    name, ver = w.name, w.version
    db.delete(w)
    db.add(
        ArchivedVersionRecord(
            entity_type="widget",
            entity_id=widget_id,
            partner_id=None,
            name=name,
            version=ver,
            action="DELETED",
            snapshot_json=snap,
            actor_email=current_user.email,
        )
    )
    log_audit_event(
        db,
        actor=current_user,
        action="CUSTOM_WIDGET_DELETED",
        entity_type="widget_definition",
        entity_id=widget_id,
        new_value={"key": snap["key"], "name": name, "version": ver},
    )
    db.commit()
    return {"deleted": True, "id": widget_id, "key": snap["key"]}


@router.post("/widgets/validate-code", response_model=WidgetCodeValidateResponse)
def validate_widget_code(
    payload: WidgetCodeValidateRequest,
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> WidgetCodeValidateResponse:
    """Validate custom Python, SQL, or Java widget logic & return its execution target."""
    code = payload.code.strip()
    warnings: list[str] = []

    if payload.execution_mode == WidgetExecutionModeEnum.PYTHON:
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return WidgetCodeValidateResponse(
                valid=False,
                execution_mode=payload.execution_mode,
                runtime_target="Polars Worker (Python 3.11 + Arrow)",
                message=f"Python syntax error at line {exc.lineno}: {exc.msg}",
            )
        allowed_imports = {"polars", "re", "math", "datetime"}
        forbidden_calls = {"eval", "exec", "open", "__import__", "compile"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    if root_mod not in allowed_imports:
                        return WidgetCodeValidateResponse(
                            valid=False,
                            execution_mode=payload.execution_mode,
                            runtime_target="Polars Worker (Python 3.11 + Arrow)",
                            message=f"Disallowed import '{alias.name}'. Only {sorted(allowed_imports)} are permitted.",
                        )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                if root_mod not in allowed_imports:
                    return WidgetCodeValidateResponse(
                        valid=False,
                        execution_mode=payload.execution_mode,
                        runtime_target="Polars Worker (Python 3.11 + Arrow)",
                        message=f"Disallowed import from '{node.module}'. Only {sorted(allowed_imports)} are permitted.",
                    )
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                return WidgetCodeValidateResponse(
                    valid=False,
                    execution_mode=payload.execution_mode,
                    runtime_target="Polars Worker (Python 3.11 + Arrow)",
                    message=f"Forbidden built-in call '{node.func.id}()' is blocked in custom Python widgets.",
                )

        has_transform = any(
            isinstance(node, ast.FunctionDef) and node.name == "transform"
            for node in tree.body
        )
        if not has_transform:
            warnings.append("Define `def transform(df, settings, csi_flags):` so the worker can invoke this widget.")
        return WidgetCodeValidateResponse(
            valid=True,
            execution_mode=payload.execution_mode,
            runtime_target="Polars Worker (Python 3.11 + Arrow)",
            message="Valid Python widget syntax. Executes vectorized in-memory on the stage DataFrame.",
            warnings=warnings,
        )

    if payload.execution_mode == WidgetExecutionModeEnum.SQL:
        upper = re.sub(r"\s+", " ", code.upper()).strip()
        forbidden = ("DROP ", "DELETE ", "TRUNCATE ", "ALTER ", "UPDATE ", "INSERT ", "GRANT ", "REVOKE ")
        hit = next((kw.strip() for kw in forbidden if kw in upper), None)
        if hit:
            return WidgetCodeValidateResponse(
                valid=False,
                execution_mode=payload.execution_mode,
                runtime_target="PostgreSQL RDS (Company / Acxiom Read-Only)",
                message=f"Forbidden SQL keyword '{hit}' detected. Custom SQL widgets must be read-only SELECT/WITH queries.",
            )
        if not (upper.startswith("SELECT ") or upper.startswith("WITH ")):
            warnings.append("Query should start with SELECT or WITH to return enrichment/suppression rows.")
        return WidgetCodeValidateResponse(
            valid=True,
            execution_mode=payload.execution_mode,
            runtime_target="PostgreSQL RDS (Company / Acxiom Read-Only)",
            message="Valid read-only SQL query. Executes against RDS warehouse and joins results to the stage DataFrame.",
            warnings=warnings,
        )

    return WidgetCodeValidateResponse(
        valid=True,
        execution_mode=payload.execution_mode,
        runtime_target="MarketFlow Built-in Polars Engine",
        message="Built-in no-code widget uses native Polars configuration.",
    )


@router.post("/widgets/{widget_id}/publish", response_model=WidgetResponse)
def publish_widget(
    widget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> WidgetDefinition:
    """Publish a widget draft (archives any prior published version of the same key)."""
    w = db.query(WidgetDefinition).filter(WidgetDefinition.id == widget_id).first()
    if w is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")
    db.query(WidgetDefinition).filter(
        WidgetDefinition.key == w.key,
        WidgetDefinition.status == WidgetStatusEnum.PUBLISHED,
        WidgetDefinition.id != w.id,
    ).update({"status": WidgetStatusEnum.ARCHIVED})
    w.status = WidgetStatusEnum.PUBLISHED
    log_audit_event(
        db,
        actor=current_user,
        action="WIDGET_PUBLISHED",
        entity_type="widget_definition",
        entity_id=w.id,
        new_value={"key": w.key, "version": w.version},
    )
    db.commit()
    db.refresh(w)
    return w


@router.get("/pipelines", response_model=list[PartnerPipelineResponse])
def list_partner_pipelines(
    partner_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)),
) -> list[PartnerPipeline]:
    """List saved flowchart pipelines (partner-scoped)."""
    if db.query(PartnerPipeline).count() == 0:
        seed_widgets_and_pipelines(db)
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    q = db.query(PartnerPipeline)
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        q = q.filter(PartnerPipeline.partner_id.in_(allowed))
    if partner_id is not None:
        q = q.filter(PartnerPipeline.partner_id == partner_id)
    return q.order_by(PartnerPipeline.partner_id.asc(), PartnerPipeline.version.desc(), PartnerPipeline.id.desc()).all()


@router.post("/pipelines", response_model=PartnerPipelineResponse, status_code=status.HTTP_201_CREATED)
def save_pipeline_draft(
    payload: PartnerPipelineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)),
) -> PartnerPipeline:
    """Save a new versioned DRAFT flowchart pipeline for a partner (add/drop/reorder/settings)."""
    check_partner_access(current_user, payload.partner_id)
    max_ver = (
        db.query(func.max(PartnerPipeline.version))
        .filter(PartnerPipeline.partner_id == payload.partner_id)
        .scalar()
        or 0
    )
    pipe = PartnerPipeline(
        partner_id=payload.partner_id,
        name=payload.name.strip(),
        version=max_ver + 1,
        status=WidgetStatusEnum.DRAFT,
        nodes_json=[n.model_dump() for n in payload.nodes_json],
        created_by_user_id=current_user.id,
    )
    db.add(pipe)
    db.flush()
    log_audit_event(
        db,
        actor=current_user,
        action="PIPELINE_DRAFT_SAVED",
        entity_type="partner_pipeline",
        entity_id=pipe.id,
        new_value={"partner_id": pipe.partner_id, "version": pipe.version, "nodes": len(payload.nodes_json)},
    )
    db.commit()
    db.refresh(pipe)
    return pipe


@router.post("/pipelines/{pipeline_id}/publish", response_model=PartnerPipelineResponse)
def publish_pipeline(
    pipeline_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> PartnerPipeline:
    """Publish a partner flowchart pipeline so live runs execute its widget arrangement."""
    pipe = db.query(PartnerPipeline).filter(PartnerPipeline.id == pipeline_id).first()
    if pipe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline not found")
    check_partner_access(current_user, pipe.partner_id)
    db.query(PartnerPipeline).filter(
        PartnerPipeline.partner_id == pipe.partner_id,
        PartnerPipeline.status == WidgetStatusEnum.PUBLISHED,
        PartnerPipeline.id != pipe.id,
    ).update({"status": WidgetStatusEnum.ARCHIVED})
    pipe.status = WidgetStatusEnum.PUBLISHED
    pipe.published_at = datetime.now(timezone.utc)
    log_audit_event(
        db,
        actor=current_user,
        action="PIPELINE_PUBLISHED",
        entity_type="partner_pipeline",
        entity_id=pipe.id,
        new_value={"partner_id": pipe.partner_id, "version": pipe.version},
    )
    db.commit()
    db.refresh(pipe)
    return pipe


@router.get("/csi-flags", response_model=list[PartnerCsiFlagResponse])
def list_csi_flags(
    partner_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)),
) -> list[PartnerCsiFlag]:
    """List Client Special Instructions (CSI) flags for a partner."""
    check_partner_access(current_user, partner_id)
    if db.query(PartnerCsiFlag).filter(PartnerCsiFlag.partner_id == partner_id).count() == 0:
        seed_widgets_and_pipelines(db)
    return (
        db.query(PartnerCsiFlag)
        .filter(PartnerCsiFlag.partner_id == partner_id)
        .order_by(PartnerCsiFlag.flag_key.asc())
        .all()
    )


@router.put("/csi-flags/{partner_id}", response_model=list[PartnerCsiFlagResponse])
def update_csi_flags(
    partner_id: int,
    payload: CsiFlagsUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> list[PartnerCsiFlag]:
    """Update per-client CSI flags (creates/updates versioned flag entries)."""
    check_partner_access(current_user, partner_id)
    for item in payload.flags:
        clean_key = item.flag_key.strip().upper()
        existing = (
            db.query(PartnerCsiFlag)
            .filter(PartnerCsiFlag.partner_id == partner_id, PartnerCsiFlag.flag_key == clean_key)
            .first()
        )
        if existing:
            existing.flag_value = item.flag_value
            if item.description:
                existing.description = item.description
            existing.version += 1
            existing.updated_by_user_id = current_user.id
        else:
            db.add(
                PartnerCsiFlag(
                    partner_id=partner_id,
                    flag_key=clean_key,
                    flag_value=item.flag_value,
                    description=item.description,
                    version=1,
                    updated_by_user_id=current_user.id,
                )
            )
    log_audit_event(
        db,
        actor=current_user,
        action="CSI_FLAGS_UPDATED",
        entity_type="partner_csi_flags",
        entity_id=partner_id,
        new_value={"flag_keys": [f.flag_key.upper() for f in payload.flags]},
    )
    db.commit()
    return (
        db.query(PartnerCsiFlag)
        .filter(PartnerCsiFlag.partner_id == partner_id)
        .order_by(PartnerCsiFlag.flag_key.asc())
        .all()
    )
