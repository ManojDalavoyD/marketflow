from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.dbm import DbmJobReport  # noqa: F401
from app.models.partner import Partner, PartnerLayout
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule
from app.models.user import RoleEnum, User
from app.services import run_service
from app.services.rules_service import DEFAULT_RULE_CONFIG
from tests.test_pipeline_end_to_end import InMemoryStorage


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _seed_user(db: Session, email: str, role: RoleEnum, partner_ids: list[int] | None = None) -> User:
    user = User(
        email=email,
        full_name=f"{role.value} User",
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        partner_ids=partner_ids or [],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(test_client: TestClient, email: str) -> str:
    res = test_client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _setup_partner_and_run(
    test_client: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> int:
    storage = InMemoryStorage()
    monkeypatch.setattr(run_service, "get_storage_backend", lambda: storage)

    admin = _seed_user(db, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db, "ops@lbg.com", RoleEnum.DATA_OPS)
    _seed_user(db, "analyst@lbg.com", RoleEnum.ANALYST, partner_ids=[1])
    _seed_user(db, "readonly@lbg.com", RoleEnum.READ_ONLY, partner_ids=[1])
    _seed_user(db, "other.analyst@lbg.com", RoleEnum.ANALYST, partner_ids=[99])

    p = Partner(
        code="BANK_DBM",
        name="DBM Test Bank",
        contact_email="partner@bankdbm.com",
        s3_landing_prefix="partners/bank_dbm/inbox/",
    )
    db.add(p)
    db.flush()
    db.add(
        PartnerLayout(
            partner_id=p.id,
            version=1,
            name="Standard",
            file_format="csv",
            column_map={
                "ID": "external_customer_id",
                "FNAME": "first_name",
                "LNAME": "last_name",
                "ADDR1": "address_line_1",
                "CITY": "city",
                "ST": "state",
                "ZIP": "zip",
                "DOB": "dob",
            },
            mandatory_source_columns=["FNAME", "LNAME", "ADDR1", "CITY", "ST", "ZIP"],
            is_active=True,
            created_by_user_id=admin.id,
        )
    )
    rs = RuleSet(
        version=1,
        name="DBM Rules",
        partner_id=None,
        effective_from=date(2026, 1, 1),
        status=RuleSetStatusEnum.ACTIVE,
        config=DEFAULT_RULE_CONFIG,
        created_by_user_id=admin.id,
    )
    rs.tolerances = [
        ToleranceRule(step_name="validation", metric_name="rejected_pct", warn_pct=20.0, stop_pct=60.0),
    ]
    db.add(rs)
    db.commit()

    ops_token = _login(test_client, "ops@lbg.com")
    csv_bytes = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"C1,Alice,Johnson,123 MAIN ST,AUSTIN,TX,78701,1985-05-10\n"
        b"C2,Bob,Smith,,AUSTIN,TX,78701,1990-01-01\n"
    )
    res = test_client.post(
        "/api/v1/runs/upload",
        headers={"Authorization": f"Bearer {ops_token}"},
        data={
            "partner_id": str(p.id),
            "campaign_code": "DBM_CAMP_1",
            "product_code": "CARD",
            "received_date": "2026-12-01",
        },
        files={"file": ("feed.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_dbm_reports_ai_propensity_masking_and_verify(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = _setup_partner_and_run(client, db_session, monkeypatch)

    admin_token = _login(client, "admin@lbg.com")
    analyst_token = _login(client, "analyst@lbg.com")
    readonly_token = _login(client, "readonly@lbg.com")
    other_token = _login(client, "other.analyst@lbg.com")

    # 1. DBM report was auto-generated with AI summary and stage breakdown
    list_res = client.get("/api/v1/dbm/reports", headers={"Authorization": f"Bearer {admin_token}"})
    assert list_res.status_code == 200
    reports = list_res.json()
    assert len(reports) == 1
    assert reports[0]["run_id"] == run_id
    assert reports[0]["recipient_email"] == "dbm-team@lbg.com"
    assert len(reports[0]["stage_breakdown"]) >= 1
    assert "predicted_conversion_rate_pct" in reports[0]["ai_conversion_summary"]

    # 2. Unmasked PII for Admin vs Masked PII for Analyst
    admin_detail = client.get(
        f"/api/v1/dbm/reports/{run_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).json()
    assert admin_detail["record_predictions"][0]["first_name"] == "ALICE"
    assert "likely_to_convert" in admin_detail["record_predictions"][0]
    assert "ai_rationale" in admin_detail["record_predictions"][0]
    assert admin_detail["experimental_ml_summary"]["available"] is True
    assert "ml_probability" in admin_detail["record_predictions"][0]
    assert "ml_reason" in admin_detail["record_predictions"][0]
    rejected_preds = [r for r in admin_detail["record_predictions"] if r["reject_reason_code"]]
    assert rejected_preds and rejected_preds[0]["reject_reason_explanation"]

    analyst_detail = client.get(
        f"/api/v1/dbm/reports/{run_id}",
        headers={"Authorization": f"Bearer {analyst_token}"},
    ).json()
    assert analyst_detail["record_predictions"][0]["first_name"] == "A****"

    # 3. Partner isolation: unassigned Analyst gets empty list and 403 on detail
    other_list = client.get("/api/v1/dbm/reports", headers={"Authorization": f"Bearer {other_token}"})
    assert other_list.status_code == 200
    assert other_list.json() == []
    assert (
        client.get(
            f"/api/v1/dbm/reports/{run_id}",
            headers={"Authorization": f"Bearer {other_token}"},
        ).status_code
        == 403
    )

    # 4. Read-only cannot verify DBM report (403); Analyst can verify (200)
    assert (
        client.post(
            f"/api/v1/dbm/reports/{run_id}/verify",
            headers={"Authorization": f"Bearer {readonly_token}"},
            json={"status": "VERIFIED"},
        ).status_code
        == 403
    )
    verify_res = client.post(
        f"/api/v1/dbm/reports/{run_id}/verify",
        headers={"Authorization": f"Bearer {analyst_token}"},
        json={"status": "VERIFIED", "notes": "Checked stage rejections & AI forecast"},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verification_status"] == "VERIFIED"
