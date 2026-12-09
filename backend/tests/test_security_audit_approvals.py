from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.pii import decrypt_pii, encrypt_pii, format_pii_record
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.approval import ApprovalRequest  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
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


def test_pii_encryption_roundtrip_and_role_masking() -> None:
    token = encrypt_pii("John Smith")
    assert token is not None and token != "John Smith"
    assert decrypt_pii(token) == "John Smith"

    sample = {
        "first_name": "John",
        "last_name": "Smith",
        "address_line_1": "123 N MAIN ST",
        "dob": "1985-04-12",
        "state": "IL",
    }
    unmasked = format_pii_record(sample, RoleEnum.DATA_OPS)
    assert unmasked["first_name"] == "John"
    assert unmasked["address_line_1"] == "123 N MAIN ST"

    masked = format_pii_record(sample, RoleEnum.READ_ONLY)
    assert masked["first_name"] == "J***"
    assert masked["last_name"] == "S****"
    assert masked["address_line_1"] == "*** N MAIN ST"
    assert masked["dob"] == "****-**-12"
    assert masked["state"] == "IL"


def test_partner_isolation_on_audit_and_approvals(client: TestClient, db_session: Session) -> None:
    _seed_user(db_session, "analyst_a@lbg.com", RoleEnum.ANALYST, partner_ids=[1])
    token_a = _login(client, "analyst_a@lbg.com")

    # Submitting approval for Partner 2 must be blocked with 403
    res = client.post(
        "/api/v1/approvals",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "request_type": "RULE_CHANGE",
            "entity_type": "rule_set",
            "entity_id": "v2",
            "partner_id": 2,
            "comment": "Trying Partner 2",
        },
    )
    assert res.status_code == 403

    # Querying Partner 2 audit logs must be blocked with 403
    audit_res = client.get(
        "/api/v1/audit-logs?partner_id=2",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert audit_res.status_code == 403


def test_maker_checker_blocks_self_approval_and_allows_second_person(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "ops1@lbg.com", RoleEnum.DATA_OPS)
    _seed_user(db_session, "ops2@lbg.com", RoleEnum.DATA_OPS)
    token1 = _login(client, "ops1@lbg.com")
    token2 = _login(client, "ops2@lbg.com")

    create_res = client.post(
        "/api/v1/approvals",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "request_type": "TOLERANCE_CHANGE",
            "entity_type": "tolerance_rule",
            "entity_id": "postal_cass",
            "partner_id": 1,
            "payload": {"warn_pct": 4.0, "stop_pct": 7.0},
            "comment": "Tighten CASS stop threshold",
        },
    )
    assert create_res.status_code == 201
    approval_id = create_res.json()["id"]

    # Self-approval must fail with 403
    self_res = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        headers={"Authorization": f"Bearer {token1}"},
        json={"approve": True, "comment": "Self approving"},
    )
    assert self_res.status_code == 403

    # Second person approves successfully
    checker_res = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        headers={"Authorization": f"Bearer {token2}"},
        json={"approve": True, "comment": "Verified and approved"},
    )
    assert checker_res.status_code == 200
    assert checker_res.json()["status"] == "APPROVED"
    assert checker_res.json()["checker_email"] == "ops2@lbg.com"

    # Immutable audit log captured login + approval request + approval decision
    admin_res = client.get(
        "/api/v1/audit-logs?entity_type=approval_request",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert admin_res.status_code == 200
    actions = [row["action"] for row in admin_res.json()]
    assert "APPROVAL_APPROVED" in actions
    assert "APPROVAL_REQUESTED" in actions
