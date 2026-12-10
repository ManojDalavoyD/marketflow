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
from app.models.reference import AddressReference, MoversReference, ReferenceDataset  # noqa: F401
from app.models.rules import RuleSet, ToleranceRule  # noqa: F401
from app.models.run import RecordLineage, Run, RunStepMetric  # noqa: F401
from app.models.suppression import StateProductExclusion, SuppressionEntry, SuppressionList  # noqa: F401
from app.models.user import RoleEnum, User
from app.services import run_service


class InMemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def put_bytes(self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self.objects[(bucket, key)] = data
        return f"s3://{bucket}/{key}"

    def get_bytes(self, bucket: str, key: str) -> bytes:
        return self.objects[(bucket, key)]

    def exists(self, bucket: str, key: str) -> bool:
        return (bucket, key) in self.objects

    def delete_object(self, bucket: str, key: str) -> None:
        self.objects.pop((bucket, key), None)

    def list_keys(self, bucket: str, prefix: str = "") -> list[str]:
        return [k for (b, k) in self.objects if b == bucket and k.startswith(prefix)]


@pytest.fixture()
def memory_storage(monkeypatch: pytest.MonkeyPatch) -> InMemoryStorage:
    store = InMemoryStorage()
    monkeypatch.setattr(run_service, "get_storage_backend", lambda: store)
    return store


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
def client(db_session: Session, memory_storage: InMemoryStorage) -> Generator[TestClient, None, None]:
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


def _setup_partner_rules_and_reference(
    client: TestClient, admin_token: str, ops_token: str, stop_pct: float = 50.0
) -> int:
    # Partner + layout
    p = client.post(
        "/api/v1/partners",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"code": "BANK_A", "name": "Bank A"},
    ).json()
    partner_id = p["id"]
    client.post(
        f"/api/v1/partners/{partner_id}/layouts",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={
            "name": "Bank A Layout",
            "file_format": "csv",
            "column_map": {
                "ID": "external_customer_id",
                "FNAME": "first_name",
                "LNAME": "last_name",
                "ADDR1": "address_line_1",
                "CITY": "city",
                "ST": "state",
                "ZIP": "zip",
                "DOB": "dob",
            },
            "mandatory_source_columns": ["FNAME", "LNAME", "ADDR1", "CITY", "ST", "ZIP"],
        },
    )

    # RuleSet + Tolerances (submitted by admin, approved by ops)
    client.post(
        "/api/v1/rules/rule-sets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "name": "Pipeline Rules v1",
            "effective_from": (date.today() - timedelta(days=1)).isoformat(),
            "tolerances": [
                {"step_name": "postal_cass", "metric_name": "not_deliverable_pct", "warn_pct": 5.0, "stop_pct": stop_pct},
            ],
            "submit_for_approval": True,
        },
    )
    approvals = client.get(
        "/api/v1/approvals?status_filter=PENDING",
        headers={"Authorization": f"Bearer {ops_token}"},
    ).json()
    client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/decide",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={"approve": True, "comment": "Activate rules"},
    )

    # Address Reference (CASS) + Movers Reference (NCOA)
    client.post(
        "/api/v1/reference/addresses?name=CASS_v1",
        headers={"Authorization": f"Bearer {ops_token}"},
        json=[
            {"std_address_line_1": "123 N MAIN ST APT 4B", "std_city": "SPRINGFIELD", "std_state": "IL", "zip5": "62701", "zip4": "1111", "is_multi_unit": False, "valid_units": []},
            {"std_address_line_1": "789 PINE RD", "std_city": "CHICAGO", "std_state": "IL", "zip5": "60601", "zip4": "2222", "is_multi_unit": False, "valid_units": []},
            {"std_address_line_1": "500 BROADWAY", "std_city": "NEW YORK", "std_state": "NY", "zip5": "10012", "zip4": "3333", "is_multi_unit": False, "valid_units": []},
        ],
    )
    client.post(
        "/api/v1/reference/movers?name=NCOA_v1",
        headers={"Authorization": f"Bearer {ops_token}"},
        json=[
            {
                "std_first_name": "JOHN",
                "std_last_name": "SMITH",
                "old_std_address": "123 N MAIN ST APT 4B",
                "old_zip5": "62701",
                "new_address_line_1": "45 OAK AVE",
                "new_city": "PEORIA",
                "new_state": "IL",
                "new_zip5": "61602",
                "new_zip4": "9999",
                "move_date": (date.today() - timedelta(days=60)).isoformat(),
            }
        ],
    )

    # State regulatory exclusion for TERM_LIFE_A in NY
    client.post(
        "/api/v1/suppression/exclusions",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={"product_code": "TERM_LIFE_A", "excluded_state": "NY", "reason": "Not approved in NY"},
    )
    return partner_id


def test_full_pipeline_end_to_end_and_lineage_masking(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    _seed_user(db_session, "readonly@lbg.com", RoleEnum.READ_ONLY, partner_ids=[1])

    admin_token = _login(client, "admin@lbg.com")
    ops_token = _login(client, "ops@lbg.com")
    ro_token = _login(client, "readonly@lbg.com")

    partner_id = _setup_partner_rules_and_reference(client, admin_token, ops_token)

    csv_content = (
        "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        "C1,john ,SMITH,123 north main street apartment 4b,springfield,il,62701,1980-05-10\n"
        "C2,john ,SMITH,123 north main street apartment 4b,springfield,il,62701,1980-05-10\n"
        "C3,Mary,Jones,789 Pine Road,Chicago,IL,60601,1985-03-15\n"
        "C4,Alex,NYUser,500 Broadway,New York,NY,10012,1975-01-01\n"
        "C5,Bad,Zip,100 Main St,Chicago,IL,ABCDE,1990-01-01\n"
    ).encode("utf-8")

    res = client.post(
        "/api/v1/runs/upload",
        headers={"Authorization": f"Bearer {ops_token}"},
        data={
            "partner_id": str(partner_id),
            "campaign_code": "CAMP2026",
            "product_code": "TERM_LIFE_A",
            "received_date": date.today().isoformat(),
        },
        files={"file": ("bank_a.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 201
    run = res.json()
    assert run["status"] == "COMPLETED"
    assert run["total_in"] == 5
    # C1 (NCOA moved -> Peoria) & C3 (Mary Jones) are MAILABLE; C2 is DUPLICATE; C4 is NY SUPPRESSED; C5 is BAD ZIP
    assert run["total_mailable"] == 2
    assert run["total_rejected"] == 3

    # Verify NCOA updated John Smith in lineage and preserved old address
    lineage_ops = client.get(
        f"/api/v1/lineage?run_id={run['id']}&external_customer_id=C1",
        headers={"Authorization": f"Bearer {ops_token}"},
    ).json()
    assert len(lineage_ops) == 1
    assert lineage_ops[0]["ncoa_updated"] is True
    assert lineage_ops[0]["address_line_1"] == "45 OAK AVE"
    assert lineage_ops[0]["city"] == "PEORIA"
    assert lineage_ops[0]["zip5"] == "61602"

    # Read-only user sees masked PII in lineage and CSV download
    lineage_ro = client.get(
        f"/api/v1/lineage?run_id={run['id']}&external_customer_id=C1",
        headers={"Authorization": f"Bearer {ro_token}"},
    ).json()
    assert lineage_ro[0]["first_name"] == "J***"
    assert lineage_ro[0]["address_line_1"] == "*** OAK AVE"

    dl_mail = client.get(
        f"/api/v1/runs/{run['id']}/download/mail",
        headers={"Authorization": f"Bearer {ro_token}"},
    )
    assert dl_mail.status_code == 200

    dl_cert = client.get(
        f"/api/v1/runs/{run['id']}/download/certificate",
        headers={"Authorization": f"Bearer {ops_token}"},
    )
    assert dl_cert.status_code == 200
    assert dl_cert.headers["content-type"] == "application/pdf"
    assert dl_cert.content.startswith(b"%PDF-")
    assert dl_mail.status_code == 200
    assert "J***" in dl_mail.text
    assert "JOHN" not in dl_mail.text


def test_tolerance_breach_pauses_and_maker_checker_resumes(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    admin_token = _login(client, "admin@lbg.com")
    ops_token = _login(client, "ops@lbg.com")

    # Strict 8% stop_pct on CASS not_deliverable_pct
    partner_id = _setup_partner_rules_and_reference(client, admin_token, ops_token, stop_pct=8.0)

    # 100% undeliverable address -> breaches 8% stop_pct
    dirty_csv = (
        "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        "C99,Jane,Doe,999 Ghost Rd,Nowhere,IL,60601,1990-01-01\n"
    ).encode("utf-8")

    res = client.post(
        "/api/v1/runs/upload",
        headers={"Authorization": f"Bearer {ops_token}"},
        data={
            "partner_id": str(partner_id),
            "campaign_code": "CAMP_DIRTY",
            "product_code": "DEFAULT",
            "received_date": date.today().isoformat(),
        },
        files={"file": ("dirty.csv", dirty_csv, "text/csv")},
    )
    assert res.status_code == 201
    run = res.json()
    assert run["status"] == "NEEDS_REVIEW"
    assert run["current_step"] == "postal_cass"

    # Ops requests override approval; Admin (second person) approves -> run resumes & completes
    rev = client.post(
        f"/api/v1/runs/{run['id']}/review",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={"action": "approve", "comment": "Proceed with test batch"},
    )
    assert rev.status_code == 200

    approvals = client.get(
        "/api/v1/approvals?status_filter=PENDING",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).json()
    assert len(approvals) == 1
    client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/decide",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approve": True, "comment": "Approved override"},
    )

    run_after = client.get(
        f"/api/v1/runs/{run['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).json()
    assert run_after["status"] == "COMPLETED"


def test_failed_run_retries_from_parquet_checkpoint(
    client: TestClient,
    db_session: Session,
) -> None:
    from app.models.run import RunStatusEnum

    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    db_session.commit()

    admin_token = _login(client, "admin@lbg.com")
    ops_token = _login(client, "ops@lbg.com")
    partner_id = _setup_partner_rules_and_reference(client, admin_token, ops_token)

    csv_content = (
        "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        "C1,Mary,Jones,789 Pine Road,Chicago,IL,60601,1985-03-15\n"
    ).encode("utf-8")

    res = client.post(
        "/api/v1/runs/upload",
        headers={"Authorization": f"Bearer {ops_token}"},
        data={
            "partner_id": str(partner_id),
            "campaign_code": "CAMP_RETRY",
            "product_code": "TERM_LIFE_A",
            "received_date": date.today().isoformat(),
        },
        files={"file": ("retry_test.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 201
    run_id = res.json()["id"]

    # Simulate a mid-pipeline failure after postal_cass (step 3), with Parquet checkpoint saved
    run_obj = db_session.query(Run).filter(Run.id == run_id).first()
    assert run_obj is not None
    run_obj.status = RunStatusEnum.FAILED
    run_obj.current_step = "postal_ncoa"
    db_session.query(RunStepMetric).filter(
        RunStepMetric.run_id == run_id,
        RunStepMetric.step_order > 3,
    ).delete()
    db_session.commit()

    retry_res = client.post(
        f"/api/v1/runs/{run_id}/retry",
        headers={"Authorization": f"Bearer {ops_token}"},
    )
    assert retry_res.status_code == 200
    body = retry_res.json()
    assert body["status"] == "COMPLETED"
    assert body["total_mailable"] == 1
    assert len(body["step_metrics"]) == 7
