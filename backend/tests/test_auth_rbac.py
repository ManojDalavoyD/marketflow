from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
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


def _login(client: TestClient, email: str, password: str = "StrongPass123!") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_login_and_me_success(client: TestClient, db_session: Session) -> None:
    _seed_user(db_session, "priya@lbg.com", RoleEnum.ANALYST, partner_ids=[1, 2])
    token = _login(client, "priya@lbg.com")

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    body = me_res.json()
    assert body["email"] == "priya@lbg.com"
    assert body["role"] == "Analyst"
    assert body["partner_ids"] == [1, 2]


def test_unauthenticated_and_bad_password_return_401(client: TestClient, db_session: Session) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)

    assert client.get("/api/v1/auth/me").status_code == 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@lbg.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401


def test_rbac_admin_can_create_and_list_users(client: TestClient, db_session: Session) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    admin_token = _login(client, "admin@lbg.com")

    create_res = client.post(
        "/api/v1/auth/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "email": "ops@lbg.com",
            "full_name": "Ops Lead",
            "password": "OpsPassword123!",
            "role": "Data Operations",
            "partner_ids": [1],
        },
    )
    assert create_res.status_code == 201
    assert create_res.json()["role"] == "Data Operations"

    list_res = client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2


@pytest.mark.parametrize(
    "role",
    [RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY],
)
def test_rbac_non_admin_blocked_with_403(
    client: TestClient,
    db_session: Session,
    role: RoleEnum,
) -> None:
    email = f"{role.name.lower()}@lbg.com"
    _seed_user(db_session, email, role)
    token = _login(client, email)

    res = client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403


def test_access_request_workflow_prevents_self_escalation(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)

    # 1. Public signup submits a PENDING request (user cannot log in yet)
    req_res = client.post(
        "/api/v1/auth/access-requests",
        json={
            "email": "new.analyst@lbg.com",
            "full_name": "New Analyst",
            "password": "NewUserPass123!",
            "requested_role": "Admin",
            "requested_partner_ids": [],
            "justification": "Need access to review BANK_A runs.",
        },
    )
    assert req_res.status_code == 201
    req_body = req_res.json()
    assert req_body["status"] == "PENDING"
    assert req_body["requested_role"] == "Admin"
    assert "hashed_password" not in req_body

    # Duplicate pending request is rejected with 409
    dup_res = client.post(
        "/api/v1/auth/access-requests",
        json={
            "email": "new.analyst@lbg.com",
            "full_name": "New Analyst",
            "password": "NewUserPass123!",
            "requested_role": "Read-only",
            "requested_partner_ids": [1],
            "justification": "Duplicate attempt.",
        },
    )
    assert dup_res.status_code == 409

    # Pending user cannot log in yet
    login_before = client.post(
        "/api/v1/auth/login",
        json={"email": "new.analyst@lbg.com", "password": "NewUserPass123!"},
    )
    assert login_before.status_code == 401

    # 2. Non-Admin (even Data Operations) cannot list or approve access requests
    ops_token = _login(client, "ops@lbg.com")
    assert (
        client.get(
            "/api/v1/auth/access-requests",
            headers={"Authorization": f"Bearer {ops_token}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/auth/access-requests/{req_body['id']}/decide",
            headers={"Authorization": f"Bearer {ops_token}"},
            json={"approve": True},
        ).status_code
        == 403
    )

    # 3. Admin approves and downgrades requested Admin -> Analyst scoped to partner [1]
    admin_token = _login(client, "admin@lbg.com")
    list_res = client.get(
        "/api/v1/auth/access-requests",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    decide_res = client.post(
        f"/api/v1/auth/access-requests/{req_body['id']}/decide",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "approve": True,
            "assigned_role": "Analyst",
            "assigned_partner_ids": [1],
            "comment": "Approved with least-privilege Analyst role",
        },
    )
    assert decide_res.status_code == 200
    decided = decide_res.json()
    assert decided["status"] == "APPROVED"
    assert decided["assigned_role"] == "Analyst"
    assert decided["assigned_partner_ids"] == [1]

    # 4. Approved user can now log in and has the Admin-assigned role & partner scope
    new_token = _login(client, "new.analyst@lbg.com", password="NewUserPass123!")
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert me_res.status_code == 200
    assert me_res.json()["role"] == "Analyst"
    assert me_res.json()["partner_ids"] == [1]


def test_access_request_rejection_blocks_login(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    admin_token = _login(client, "admin@lbg.com")

    req_res = client.post(
        "/api/v1/auth/access-requests",
        json={
            "email": "rejected.user@lbg.com",
            "full_name": "Rejected User",
            "password": "RejectPass123!",
            "requested_role": "Read-only",
            "requested_partner_ids": [1],
            "justification": "Testing rejection flow.",
        },
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]

    reject_res = client.post(
        f"/api/v1/auth/access-requests/{req_id}/decide",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approve": False, "comment": "Not authorized"},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "REJECTED"

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "rejected.user@lbg.com", "password": "RejectPass123!"},
    )
    assert login_res.status_code == 401


def test_public_active_partners_list_for_signup(
    client: TestClient,
    db_session: Session,
) -> None:
    from app.models.partner import Partner

    db_session.add(
        Partner(
            code="ACTIVE_BANK",
            name="Active Bank",
            contact_email="secret@active.com",
            s3_landing_prefix="partners/active/inbox/",
            is_active=True,
        )
    )
    db_session.add(
        Partner(
            code="INACTIVE_BANK",
            name="Inactive Bank",
            contact_email="secret@inactive.com",
            s3_landing_prefix="partners/inactive/inbox/",
            is_active=False,
        )
    )
    db_session.commit()

    res = client.get("/api/v1/partners/public")
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 1
    assert body[0]["code"] == "ACTIVE_BANK"
    assert body[0]["name"] == "Active Bank"
    assert "contact_email" not in body[0]
    assert "s3_landing_prefix" not in body[0]
