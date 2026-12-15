from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule
from app.models.run import Run
from app.models.suppression import SuppressionEntry, SuppressionList, SuppressionStatusEnum
from app.models.user import RoleEnum, User
from app.models.widgets import ArchivedVersionRecord, PartnerPipeline, WidgetDefinition, WidgetStatusEnum
from app.services.audit_service import log_audit_event
from app.services.widget_service import CANONICAL_WIDGETS

_CANONICAL_WIDGET_KEYS = {w["key"] for w in CANONICAL_WIDGETS}

router = APIRouter(prefix="/api/v1/versions", tags=["versions-archive"])


@router.get("/catalog")
def list_versions_catalog(
    partner_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)),
) -> dict[str, object]:
    """Return active, draft, and archived versions of Pipelines, RuleSets, and Suppression Lists."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    allowed = get_accessible_partner_ids(current_user)

    pq = db.query(PartnerPipeline)
    if allowed is not None:
        pq = pq.filter(PartnerPipeline.partner_id.in_(allowed))
    if partner_id is not None:
        pq = pq.filter(PartnerPipeline.partner_id == partner_id)
    pipelines = pq.order_by(PartnerPipeline.id.desc()).all()

    rq = db.query(RuleSet).options(joinedload(RuleSet.tolerances))
    if allowed is not None:
        rq = rq.filter((RuleSet.partner_id.is_(None)) | (RuleSet.partner_id.in_(allowed)))
    if partner_id is not None:
        rq = rq.filter((RuleSet.partner_id.is_(None)) | (RuleSet.partner_id == partner_id))
    rule_sets = rq.order_by(RuleSet.id.desc()).all()

    sq = db.query(SuppressionList)
    supp_lists = sq.order_by(SuppressionList.id.desc()).all()

    custom_widgets = (
        db.query(WidgetDefinition)
        .filter(WidgetDefinition.key.notin_(_CANONICAL_WIDGET_KEYS))
        .order_by(WidgetDefinition.id.desc())
        .all()
    )

    items: list[dict[str, object]] = []
    for p in pipelines:
        items.append(
            {
                "entity_type": "pipeline",
                "entity_id": p.id,
                "partner_id": p.partner_id,
                "name": p.name,
                "version": p.version,
                "status": p.status.value,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "summary": f"{len([n for n in (p.nodes_json or []) if n.get('enabled')])}/{len(p.nodes_json or [])} active widgets",
                "details": {"nodes_json": p.nodes_json or []},
            }
        )
    for r in rule_sets:
        items.append(
            {
                "entity_type": "rule_set",
                "entity_id": r.id,
                "partner_id": r.partner_id,
                "name": r.name,
                "version": r.version,
                "status": r.status.value,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "summary": f"{len(r.tolerances or [])} tolerance rule(s)",
                "details": {
                    "config": r.config or {},
                    "tolerances": [
                        {
                            "step_name": t.step_name,
                            "metric_name": t.metric_name,
                            "warn_pct": t.warn_pct,
                            "stop_pct": t.stop_pct,
                        }
                        for t in (r.tolerances or [])
                    ],
                },
            }
        )
    for s in supp_lists:
        items.append(
            {
                "entity_type": "suppression_list",
                "entity_id": s.id,
                "partner_id": None,
                "name": s.name,
                "version": s.version,
                "status": s.status.value,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "summary": f"{s.list_type} · {s.record_count:,} row(s) · {s.product_code or 'Global'}",
                "details": {
                    "list_type": s.list_type.value if hasattr(s.list_type, "value") else str(s.list_type),
                    "product_code": s.product_code,
                    "source_system": s.source_system,
                    "record_count": s.record_count,
                },
            }
        )
    for cw in custom_widgets:
        items.append(
            {
                "entity_type": "widget",
                "entity_id": cw.id,
                "partner_id": None,
                "name": cw.name,
                "version": cw.version,
                "status": cw.status.value,
                "created_at": cw.created_at.isoformat() if cw.created_at else None,
                "summary": f"Stage {cw.stage_number} · {cw.execution_mode.value} · {cw.key}",
                "details": {
                    "key": cw.key,
                    "stage_number": cw.stage_number,
                    "stage_name": cw.stage_name,
                    "execution_mode": cw.execution_mode.value,
                    "description": cw.description,
                    "custom_code": cw.custom_code,
                },
            }
        )

    logs = db.query(ArchivedVersionRecord).order_by(ArchivedVersionRecord.id.desc()).limit(50).all()
    return {
        "items": items,
        "archive_logs": [
            {
                "id": log.id,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "partner_id": log.partner_id,
                "name": log.name,
                "version": log.version,
                "action": log.action,
                "actor_email": log.actor_email,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
    }


@router.post("/{entity_type}/{entity_id}/archive")
def archive_version(
    entity_type: str,
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, object]:
    """Archive a Pipeline, RuleSet, or Suppression List and persist an RDS snapshot."""
    if entity_type == "pipeline":
        obj = db.query(PartnerPipeline).filter(PartnerPipeline.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Pipeline version not found")
        check_partner_access(current_user, obj.partner_id)
        obj.status = WidgetStatusEnum.ARCHIVED
        snap = {"nodes_json": obj.nodes_json}
        pid, name, ver = obj.partner_id, obj.name, obj.version
    elif entity_type == "rule_set":
        obj = db.query(RuleSet).filter(RuleSet.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="RuleSet version not found")
        if obj.partner_id is not None:
            check_partner_access(current_user, obj.partner_id)
        obj.status = RuleSetStatusEnum.ARCHIVED
        snap = {"config": obj.config}
        pid, name, ver = obj.partner_id, obj.name, obj.version
    elif entity_type == "suppression_list":
        obj = db.query(SuppressionList).filter(SuppressionList.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Suppression List version not found")
        obj.status = SuppressionStatusEnum.ARCHIVED
        snap = {"list_type": str(obj.list_type), "product_code": obj.product_code, "record_count": obj.record_count}
        pid, name, ver = None, obj.name, obj.version
    elif entity_type == "widget":
        obj = db.query(WidgetDefinition).filter(WidgetDefinition.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Custom widget not found")
        if obj.key in _CANONICAL_WIDGET_KEYS:
            raise HTTPException(status_code=400, detail="Canonical built-in widgets cannot be archived")
        obj.status = WidgetStatusEnum.ARCHIVED
        snap = {"key": obj.key, "stage_number": obj.stage_number, "execution_mode": obj.execution_mode.value, "custom_code": obj.custom_code}
        pid, name, ver = None, obj.name, obj.version
    else:
        raise HTTPException(status_code=400, detail="Invalid entity_type; expected pipeline, rule_set, suppression_list, or widget")

    db.add(
        ArchivedVersionRecord(
            entity_type=entity_type,
            entity_id=entity_id,
            partner_id=pid,
            name=name,
            version=ver,
            action="ARCHIVED",
            snapshot_json=snap,
            actor_email=current_user.email,
        )
    )
    log_audit_event(
        db,
        actor=current_user,
        action="VERSION_ARCHIVED",
        entity_type=entity_type,
        entity_id=entity_id,
        new_value={"name": name, "version": ver},
    )
    db.commit()
    return {"status": "ARCHIVED", "entity_type": entity_type, "entity_id": entity_id}


@router.delete("/{entity_type}/{entity_id}", status_code=status.HTTP_200_OK)
def delete_archived_version(
    entity_type: str,
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, object]:
    """Permanently delete an ARCHIVED Pipeline, RuleSet, or Suppression List after detaching historical Run FKs."""
    if entity_type == "pipeline":
        obj = db.query(PartnerPipeline).filter(PartnerPipeline.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Pipeline version not found")
        check_partner_access(current_user, obj.partner_id)
        if obj.status != WidgetStatusEnum.ARCHIVED:
            raise HTTPException(status_code=400, detail="Only ARCHIVED pipelines can be deleted. Archive it first.")
        db.query(Run).filter(Run.pipeline_id == entity_id).update({"pipeline_id": None})
        snap = {"nodes_json": obj.nodes_json}
        pid, name, ver = obj.partner_id, obj.name, obj.version
        db.delete(obj)
    elif entity_type == "rule_set":
        obj = db.query(RuleSet).filter(RuleSet.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="RuleSet version not found")
        if obj.partner_id is not None:
            check_partner_access(current_user, obj.partner_id)
        if obj.status != RuleSetStatusEnum.ARCHIVED:
            raise HTTPException(status_code=400, detail="Only ARCHIVED rule sets can be deleted. Archive it first.")
        db.query(Run).filter(Run.rule_set_id == entity_id).update({"rule_set_id": None})
        db.query(ToleranceRule).filter(ToleranceRule.rule_set_id == entity_id).delete()
        snap = {"config": obj.config}
        pid, name, ver = obj.partner_id, obj.name, obj.version
        db.delete(obj)
    elif entity_type == "suppression_list":
        obj = db.query(SuppressionList).filter(SuppressionList.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Suppression List version not found")
        if obj.status != SuppressionStatusEnum.ARCHIVED:
            raise HTTPException(status_code=400, detail="Only ARCHIVED suppression lists can be deleted. Archive it first.")
        db.query(Run).filter(Run.job_suppression_list_id == entity_id).update({"job_suppression_list_id": None})
        db.query(SuppressionEntry).filter(SuppressionEntry.list_id == entity_id).delete()
        snap = {"list_type": str(obj.list_type), "product_code": obj.product_code, "record_count": obj.record_count}
        pid, name, ver = None, obj.name, obj.version
        db.delete(obj)
    elif entity_type == "widget":
        obj = db.query(WidgetDefinition).filter(WidgetDefinition.id == entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Custom widget not found")
        if obj.key in _CANONICAL_WIDGET_KEYS:
            raise HTTPException(status_code=400, detail="Canonical built-in widgets cannot be deleted")
        if obj.status != WidgetStatusEnum.ARCHIVED:
            raise HTTPException(status_code=400, detail="Only ARCHIVED custom widgets can be deleted. Archive it first.")
        snap = {"key": obj.key, "stage_number": obj.stage_number, "execution_mode": obj.execution_mode.value, "custom_code": obj.custom_code}
        pid, name, ver = None, obj.name, obj.version
        db.delete(obj)
    else:
        raise HTTPException(status_code=400, detail="Invalid entity_type")

    db.add(
        ArchivedVersionRecord(
            entity_type=entity_type,
            entity_id=entity_id,
            partner_id=pid,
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
        action="ARCHIVED_VERSION_DELETED",
        entity_type=entity_type,
        entity_id=entity_id,
        new_value={"name": name, "version": ver},
    )
    db.commit()
    return {"status": "DELETED", "entity_type": entity_type, "entity_id": entity_id}
