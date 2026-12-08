from collections.abc import Generator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.approval import ApprovalRequest  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.partner import Partner, PartnerLayout  # noqa: F401
from app.models.rules import RuleSet, ToleranceRule  # noqa: F401
from app.models.user import RoleEnum, User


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


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_partner_onboarding_and_reusable_layout_versioning(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    admin_token = _login(client, "admin@lbg.com")
    ops_token = _login(client, "ops@lbg.com")

    p_res = client.post(
        "/api/v1/partners",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "code": "BANK_A",
            "name": "First Horizon Bank",
            "contact_email": "feeds@banka.com",
            "delivery_schedule_cron": "0 6 * * 1",
        },
    )
    assert p_res.status_code == 201
    partner_id = p_res.json()["id"]
    assert p_res.json()["s3_landing_prefix"] == "partners/bank_a/inbox/"

    # Save layout v1 then v2
    l1 = client.post(
        f"/api/v1/partners/{partner_id}/layouts",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={
            "name": "Bank A Weekly CSV",
            "file_format": "csv",
            "column_map": {"FNAME": "first_name", "LNAME": "last_name", "ZIP": "zip"},
            "mandatory_source_columns": ["FNAME", "LNAME", "ZIP"],
        },
    )
    assert l1.status_code == 201
    assert l1.json()["version"] == 1

    l2 = client.post(
        f"/api/v1/partners/{partner_id}/layouts",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={
            "name": "Bank A Weekly CSV v2",
            "file_format": "csv",
            "column_map": {"FIRST": "first_name", "LAST": "last_name", "POSTAL": "zip"},
            "mandatory_source_columns": ["FIRST", "LAST", "POSTAL"],
        },
    )
    assert l2.status_code == 201
    assert l2.json()["version"] == 2

    layouts = client.get(
        f"/api/v1/partners/{partner_id}/layouts",
        headers={"Authorization": f"Bearer {ops_token}"},
    ).json()
    assert len(layouts) == 2
    assert layouts[0]["version"] == 2
    assert layouts[0]["is_active"] is True
    assert layouts[1]["is_active"] is False


def test_versioned_rules_and_tolerances_activated_by_maker_checker(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "maker@lbg.com", RoleEnum.ANALYST)
    _seed_user(db_session, "checker@lbg.com", RoleEnum.DATA_OPS)
    maker_token = _login(client, "maker@lbg.com")
    checker_token = _login(client, "checker@lbg.com")

    today = date.today()
    rs_res = client.post(
        "/api/v1/rules/rule-sets",
        headers={"Authorization": f"Bearer {maker_token}"},
        json={
            "name": "Global Standard Rules v1",
            "effective_from": (today - timedelta(days=1)).isoformat(),
            "config": {"validation": {"min_age": 21, "max_age": 80}},
            "tolerances": [
                {"step_name": "postal_cass", "metric_name": "not_deliverable_pct", "warn_pct": 5.0, "stop_pct": 8.0},
                {"step_name": "deduplication", "metric_name": "duplicate_pct", "warn_pct": 5.0, "stop_pct": 15.0},
            ],
            "submit_for_approval": True,
        },
    )
    assert rs_res.status_code == 201
    assert rs_res.json()["status"] == "PENDING_APPROVAL"

    # Not active yet
    eff_before = client.get(
        "/api/v1/rules/effective",
        headers={"Authorization": f"Bearer {maker_token}"},
    )
    assert eff_before.status_code == 404

    # Checker approves the pending RULE_CHANGE approval
    approvals = client.get(
        "/api/v1/approvals?status_filter=PENDING",
        headers={"Authorization": f"Bearer {checker_token}"},
    ).json()
    assert len(approvals) == 1
    decide = client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/decide",
        headers={"Authorization": f"Bearer {checker_token}"},
        json={"approve": True, "comment": "Approved v1 rules"},
    )
    assert decide.status_code == 200
    assert decide.json()["status"] == "APPROVED"

    # Now active and resolvable by effective date
    eff_after = client.get(
        "/api/v1/rules/effective",
        headers={"Authorization": f"Bearer {maker_token}"},
    )
    assert eff_after.status_code == 200
    body = eff_after.json()
    assert body["status"] == "ACTIVE"
    assert body["config"]["validation"]["min_age"] == 21
    assert len(body["tolerances"]) == 2
