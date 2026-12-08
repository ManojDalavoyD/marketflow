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
