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


def _seed(db: Session, email: str, role: RoleEnum, partner_ids: list[int] | None = None) -> User:
    user = User(
        email=email,
        full_name=f"{role.value} User",
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        partner_ids=partner_ids if partner_ids is not None else [],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _token(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _setup_two_partners_and_run(
    client: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[int, int, int]:
    storage = InMemoryStorage()
    monkeypatch.setattr(run_service, "get_storage_backend", lambda: storage)

    admin = _seed(db, "admin@lbg.com", RoleEnum.ADMIN, [])
    _seed(db, "ops@lbg.com", RoleEnum.DATA_OPS, [])
    _seed(db, "analyst_p1@lbg.com", RoleEnum.ANALYST, [1])
    _seed(db, "readonly_p1@lbg.com", RoleEnum.READ_ONLY, [1])
    _seed(db, "analyst_empty@lbg.com", RoleEnum.ANALYST, [])
    _seed(db, "readonly_empty@lbg.com", RoleEnum.READ_ONLY, [])

    p1 = Partner(code="BANK_1", name="Bank One", contact_email="b1@test.com", s3_landing_prefix="p1/")
    p2 = Partner(code="BANK_2", name="Bank Two", contact_email="b2@test.com", s3_landing_prefix="p2/")
    db.add_all([p1, p2])
    db.flush()

    for p in (p1, p2):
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
        name="Audit Rules",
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

    ops_tok = _token(client, "ops@lbg.com")
    csv_bytes = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"C1,Alice,Johnson,123 MAIN ST,AUSTIN,TX,78701,1985-05-10\n"
    )
    r1 = client.post(
        "/api/v1/runs/upload",
        headers={"Authorization": f"Bearer {ops_tok}"},
        data={"partner_id": str(p1.id), "campaign_code": "C1", "product_code": "CARD", "received_date": "2026-12-01"},
        files={"file": ("p1.csv", csv_bytes, "text/csv")},
    ).json()["id"]
    r2 = client.post(
        "/api/v1/runs/upload",
        headers={"Authorization": f"Bearer {ops_tok}"},
        data={"partner_id": str(p2.id), "campaign_code": "C2", "product_code": "CARD", "received_date": "2026-12-01"},
        files={"file": ("p2.csv", csv_bytes, "text/csv")},
    ).json()["id"]
    return p1.id, r1, r2


def test_empty_partner_ids_never_grant_global_access(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    p1_id, r1_id, r2_id = _setup_two_partners_and_run(client, db_session, monkeypatch)

    for email in ("analyst_empty@lbg.com", "readonly_empty@lbg.com"):
        tok = _token(client, email)
        h = {"Authorization": f"Bearer {tok}"}
        assert client.get("/api/v1/partners", headers=h).json() == []
        assert client.get("/api/v1/runs", headers=h).json() == []
        assert client.get("/api/v1/lineage", headers=h).json() == []
        assert client.get("/api/v1/dbm/reports", headers=h).json() == []
        assert client.get("/api/v1/operations/metrics", headers=h).json()["total_records_in"] == 0
        assert client.get(f"/api/v1/runs/{r1_id}", headers=h).status_code == 403
        assert client.get(f"/api/v1/runs/{r2_id}/download/mail", headers=h).status_code == 403
        assert client.get(f"/api/v1/partners/{p1_id}/layouts", headers=h).status_code == 403


def test_partner_isolation_and_pii_export_masking(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, r1_id, r2_id = _setup_two_partners_and_run(client, db_session, monkeypatch)

    ops_h = {"Authorization": f"Bearer {_token(client, 'ops@lbg.com')}"}
    ana_h = {"Authorization": f"Bearer {_token(client, 'analyst_p1@lbg.com')}"}
    ro_h = {"Authorization": f"Bearer {_token(client, 'readonly_p1@lbg.com')}"}

    # Assigned partner allowed, unassigned partner blocked (403)
    assert client.get(f"/api/v1/runs/{r1_id}", headers=ana_h).status_code == 200
    assert client.get(f"/api/v1/runs/{r2_id}", headers=ana_h).status_code == 403
    assert client.get(f"/api/v1/runs/{r2_id}", headers=ro_h).status_code == 403
    assert client.get(f"/api/v1/runs/{r2_id}/download/mail", headers=ro_h).status_code == 403

    # Scoped metrics only count partner 1 (1 record, not 2)
    assert client.get("/api/v1/operations/metrics", headers=ana_h).json()["total_records_in"] == 1
    assert client.get("/api/v1/operations/metrics", headers=ops_h).json()["total_records_in"] == 2

    # PII export masking: Data Ops unmasked, Analyst & Read-only masked (on rejects CSV since no CASS ref seeded)
    ops_csv = client.get(f"/api/v1/runs/{r1_id}/download/rejects", headers=ops_h).text
    ana_csv = client.get(f"/api/v1/runs/{r1_id}/download/rejects", headers=ana_h).text
    ro_csv = client.get(f"/api/v1/runs/{r1_id}/download/rejects", headers=ro_h).text

    assert "Alice" in ops_csv and "123 MAIN ST" in ops_csv
    assert "Alice" not in ana_csv and "A****" in ana_csv and "*** MAIN ST" in ana_csv
    assert "Alice" not in ro_csv and "A****" in ro_csv and "*** MAIN ST" in ro_csv


def test_readonly_blocked_from_all_modifications_and_admin_actions(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    p1_id, r1_id, _ = _setup_two_partners_and_run(client, db_session, monkeypatch)
    ro_h = {"Authorization": f"Bearer {_token(client, 'readonly_p1@lbg.com')}"}
    ops_h = {"Authorization": f"Bearer {_token(client, 'ops@lbg.com')}"}

    # Read-only modification attempts -> 403
    assert client.post(f"/api/v1/runs/{r1_id}/review", headers=ro_h, json={"action": "reject"}).status_code == 403
    assert client.post("/api/v1/rules/sandbox", headers=ro_h, json={"run_id": r1_id, "draft_config": {}}).status_code == 403
    assert client.post("/api/v1/dbm/reports/1/verify", headers=ro_h, json={"status": "VERIFIED"}).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=ro_h).status_code == 403
    assert client.get("/api/v1/approvals", headers=ro_h).status_code == 403

    # Admin-only endpoints blocked for Data Operations & Read-only -> 403
    for h in (ops_h, ro_h):
        assert client.get("/api/v1/auth/users", headers=h).status_code == 403
        assert client.patch("/api/v1/auth/users/1", headers=h, json={"role": "Admin"}).status_code == 403
        assert (
            client.post(
                "/api/v1/partners",
                headers=h,
                json={"code": "X", "name": "X", "s3_landing_prefix": "x/"},
            ).status_code
            == 403
        )
        assert client.post("/api/v1/operations/purge", headers=h, json={}).status_code == 403
        assert p1_id > 0


def test_user_suspension_and_self_protection(
    client: TestClient,
    db_session: Session,
) -> None:
    admin = _seed(db_session, "admin@lbg.com", RoleEnum.ADMIN, [])
    analyst = _seed(db_session, "analyst@lbg.com", RoleEnum.ANALYST, [1])

    admin_h = {"Authorization": f"Bearer {_token(client, 'admin@lbg.com')}"}
    analyst_tok = _token(client, "analyst@lbg.com")

    # Admin cannot suspend or demote self -> 400
    assert (
        client.patch(f"/api/v1/auth/users/{admin.id}", headers=admin_h, json={"is_active": False}).status_code == 400
    )
    assert (
        client.patch(f"/api/v1/auth/users/{admin.id}", headers=admin_h, json={"role": "Analyst"}).status_code == 400
    )

    # Admin suspends analyst -> existing JWT fails (401) and login fails (403)
    suspend_res = client.patch(
        f"/api/v1/auth/users/{analyst.id}",
        headers=admin_h,
        json={"is_active": False},
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["is_active"] is False

    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {analyst_tok}"}).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@lbg.com", "password": "StrongPass123!"},
        ).status_code
        == 403
    )
