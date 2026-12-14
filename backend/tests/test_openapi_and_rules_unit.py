from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.main import app
from app.models.partner import Partner
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule
from app.models.user import RoleEnum, User
from app.pipeline.engine import evaluate_step_tolerance
from app.services.rules_service import DEFAULT_RULE_CONFIG, resolve_effective_rule_set

client = TestClient(app)


def test_openapi_schema_contains_core_endpoints() -> None:
    res = client.get("/openapi.json")
    assert res.status_code == 200
    spec = res.json()
    paths = spec["paths"]
    for required_path in [
        "/health",
        "/api/v1/auth/login",
        "/api/v1/runs/upload",
        "/api/v1/runs/{run_id}/retry",
        "/api/v1/suppression/job-only",
        "/api/v1/rules/sandbox",
        "/api/v1/dbm/reports",
    ]:
        assert required_path in paths, f"Missing OpenAPI path: {required_path}"


def test_evaluate_step_tolerance_ok_warning_stop() -> None:
    tols = [ToleranceRule(step_name="postal_cass", metric_name="not_deliverable_pct", warn_pct=5.0, stop_pct=10.0)]

    status_ok, _ = evaluate_step_tolerance("postal_cass", 100, 2, {"CASS_NOT_DELIVERABLE": 2}, tols)
    assert status_ok == "OK"

    status_warn, _ = evaluate_step_tolerance("postal_cass", 100, 7, {"CASS_NOT_DELIVERABLE": 7}, tols)
    assert status_warn == "WARNING"

    status_stop, _ = evaluate_step_tolerance("postal_cass", 100, 12, {"CASS_NOT_DELIVERABLE": 12}, tols)
    assert status_stop == "STOP"


def test_resolve_effective_rule_set_partner_over_global() -> None:
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    db_session = sessionmaker(bind=eng)()
    try:
        user = User(email="rules_unit@lbg.com", full_name="Rules Unit", hashed_password="x", role=RoleEnum.ADMIN)
        db_session.add(user)
        db_session.flush()

        partner = Partner(code="BANK_RU", name="Rules Unit Bank", s3_landing_prefix="partners/ru/inbox/")
        db_session.add(partner)
        db_session.flush()

        global_rs = RuleSet(
            version=1,
            name="Global Rules",
            partner_id=None,
            effective_from=date(2025, 1, 1),
            status=RuleSetStatusEnum.ACTIVE,
            config=DEFAULT_RULE_CONFIG,
            created_by_user_id=user.id,
        )
        partner_rs = RuleSet(
            version=1,
            name="Partner Override Rules",
            partner_id=partner.id,
            effective_from=date(2025, 6, 1),
            status=RuleSetStatusEnum.ACTIVE,
            config=DEFAULT_RULE_CONFIG,
            created_by_user_id=user.id,
        )
        db_session.add_all([global_rs, partner_rs])
        db_session.commit()

        resolved_partner = resolve_effective_rule_set(db_session, partner_id=partner.id, as_of_date=date(2026, 1, 1))
        assert resolved_partner is not None
        assert resolved_partner.id == partner_rs.id

        resolved_global = resolve_effective_rule_set(db_session, partner_id=99999, as_of_date=date(2026, 1, 1))
        assert resolved_global is not None
        assert resolved_global.id == global_rs.id
    finally:
        db_session.close()
        eng.dispose()
