from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.init_db import init_db  # noqa: F401
from app.db.session import get_db
from app.main import app
from app.models.audit import AuditLog
from app.models.run import RecordLineage, Run
from app.models.user import RoleEnum, User
from app.services import intake_service, notification_service, operations_service, run_service, sandbox_service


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


class RecordingNotifier:
    def __init__(self) -> None:
        self.emails: list[tuple[str, str]] = []
        self.teams: list[str] = []

    def send_email(self, to_email: str, subject: str, body: str) -> None:
        self.emails.append((to_email, subject))

    def send_teams(self, title: str, message: str) -> None:
        self.teams.append(title)


@pytest.fixture()
def memory_storage(monkeypatch: pytest.MonkeyPatch) -> InMemoryStorage:
    store = InMemoryStorage()
    monkeypatch.setattr(run_service, "get_storage_backend", lambda: store)
    monkeypatch.setattr(intake_service, "get_storage_backend", lambda: store)
    monkeypatch.setattr(sandbox_service, "get_storage_backend", lambda: store)
    monkeypatch.setattr(operations_service, "get_storage_backend", lambda: store)
    return store


@pytest.fixture()
def notifier(monkeypatch: pytest.MonkeyPatch) -> RecordingNotifier:
    rec = RecordingNotifier()
    monkeypatch.setattr(notification_service, "get_notification_backend", lambda: rec)
    return rec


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
def client(
    db_session: Session, memory_storage: InMemoryStorage, notifier: RecordingNotifier
) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _seed_user(db: Session, email: str, role: RoleEnum) -> User:
    user = User(
        email=email,
        full_name=f"{role.value} User",
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        partner_ids=[],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_s3_auto_intake_duplicate_guard_sandbox_and_purge(
    client: TestClient,
    db_session: Session,
    memory_storage: InMemoryStorage,
    notifier: RecordingNotifier,
) -> None:
    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    admin_token = _login(client, "admin@lbg.com")
    ops_token = _login(client, "ops@lbg.com")

    # Onboard partner + layout + CASS address ref
    p = client.post(
        "/api/v1/partners",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"code": "BANK_AUTO", "name": "Auto Bank", "contact_email": "ops@bankauto.com"},
    ).json()
    partner_id = p["id"]
    client.post(
        f"/api/v1/partners/{partner_id}/layouts",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={
            "name": "Auto Layout",
            "file_format": "csv",
            "column_map": {
                "FNAME": "first_name",
                "LNAME": "last_name",
                "ADDR1": "address_line_1",
                "CITY": "city",
                "ST": "state",
                "ZIP": "zip",
            },
            "mandatory_source_columns": ["FNAME", "LNAME", "ADDR1", "CITY", "ST", "ZIP"],
        },
    )
    client.post(
        "/api/v1/reference/addresses?name=CASS_Auto",
        headers={"Authorization": f"Bearer {ops_token}"},
        json=[
            {"std_address_line_1": "100 ELM ST", "std_city": "AUSTIN", "std_state": "TX", "zip5": "78701", "zip4": "1000", "is_multi_unit": False, "valid_units": []},
            {"std_address_line_1": "200 OAK ST", "std_city": "AUSTIN", "std_state": "TX", "zip5": "78701", "zip4": "2000", "is_multi_unit": False, "valid_units": []},
        ],
    )

    # Drop file in S3 landing bucket
    settings = get_settings()
    landing_key = f"{p['s3_landing_prefix']}weekly_drop.csv"
    csv_bytes = (
        "FNAME,LNAME,ADDR1,CITY,ST,ZIP\n"
        "Alice,Walker,100 Elm St,Austin,TX,78701\n"
        "Bob,Taylor,200 Oak St,Austin,TX,78701\n"
    ).encode("utf-8")
    memory_storage.put_bytes(settings.s3_bucket_landing, landing_key, csv_bytes)

    # 1st poll triggers run & sends notification
    poll1 = client.post(
        "/api/v1/operations/poll-intake",
        headers={"Authorization": f"Bearer {ops_token}"},
    )
    assert poll1.status_code == 200
    assert poll1.json()["runs_triggered"] == 1
    assert len(notifier.emails) == 2
    recipients = {email for email, _ in notifier.emails}
    assert recipients == {"ops@bankauto.com", "dbm-team@lbg.com"}

    # 2nd poll skips duplicate SHA-256
    poll2 = client.post(
        "/api/v1/operations/poll-intake",
        headers={"Authorization": f"Bearer {ops_token}"},
    )
    assert poll2.status_code == 200
    assert poll2.json()["runs_triggered"] == 0
    assert db_session.query(AuditLog).filter(AuditLog.action == "DUPLICATE_FILE_SKIPPED").count() == 1

    run = db_session.query(Run).first()
    assert run is not None and run.total_mailable == 2

    # Rules Sandbox: test max_mail_quantity=1 without mutating production run
    sb = client.post(
        "/api/v1/rules/sandbox",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={"run_id": run.id, "draft_config": {"selection": {"max_mail_quantity": 1}}},
    )
    assert sb.status_code == 200
    assert sb.json()["baseline_mailable"] == 2
    assert sb.json()["sandbox_mailable"] == 1
    assert sb.json()["mailable_delta"] == -1

    # Operational health, metrics & schedule
    assert client.get("/api/v1/operations/health").status_code == 200
    m = client.get("/api/v1/operations/metrics", headers={"Authorization": f"Bearer {ops_token}"}).json()
    assert m["total_records_mailable"] == 2

    sched = client.post(
        "/api/v1/operations/schedules",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={"partner_id": partner_id, "campaign_code": "AUTO_WEEKLY", "cron_expr": "0 6 * * 1"},
    )
    assert sched.status_code == 201

    # Audited purge (retention_days_override=0 purges immediately)
    purge = client.post(
        "/api/v1/operations/purge",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"retention_days_override": 0},
    )
    assert purge.status_code == 200
    assert purge.json()["purged_runs"] == 1
    assert purge.json()["purged_lineage_rows"] == 2
    assert not memory_storage.exists(settings.s3_bucket_raw, run.raw_storage_key)
    lineage_row = db_session.query(RecordLineage).first()
    assert lineage_row is not None and lineage_row.encrypted_first_name is None
    assert db_session.query(AuditLog).filter(AuditLog.action == "AUDIT_PURGE_EXECUTED").count() == 1


def test_sqs_s3_event_consumer_processes_and_skips_duplicates(
    client: TestClient,
    db_session: Session,
    memory_storage: InMemoryStorage,
    notifier: RecordingNotifier,
) -> None:
    import json
    from app.services.intake_service import consume_sqs_intake_events

    class FakeSqsClient:
        def __init__(self, messages: list[dict]) -> None:
            self.messages = list(messages)
            self.deleted: list[str] = []

        def receive_message(self, **kwargs):  # type: ignore[no-untyped-def]
            batch = list(self.messages)
            self.messages.clear()
            return {"Messages": batch}

        def delete_message(self, QueueUrl: str, ReceiptHandle: str) -> None:
            self.deleted.append(ReceiptHandle)

    _seed_user(db_session, "admin@lbg.com", RoleEnum.ADMIN)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    admin_token = _login(client, "admin@lbg.com")
    ops_token = _login(client, "ops@lbg.com")

    p = client.post(
        "/api/v1/partners",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"code": "BANK_SQS", "name": "SQS Bank", "contact_email": "ops@banksqs.com"},
    ).json()
    client.post(
        f"/api/v1/partners/{p['id']}/layouts",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={
            "name": "SQS Layout",
            "file_format": "csv",
            "column_map": {
                "FNAME": "first_name",
                "LNAME": "last_name",
                "ADDR1": "address_line_1",
                "CITY": "city",
                "ST": "state",
                "ZIP": "zip",
            },
            "mandatory_source_columns": ["FNAME", "LNAME", "ADDR1", "CITY", "ST", "ZIP"],
        },
    )
    client.post(
        "/api/v1/reference/addresses?name=CASS_SQS",
        headers={"Authorization": f"Bearer {ops_token}"},
        json=[
            {
                "std_address_line_1": "500 CONGRESS AVE",
                "std_city": "AUSTIN",
                "std_state": "TX",
                "zip5": "78701",
                "zip4": "1111",
                "is_multi_unit": False,
                "valid_units": [],
            }
        ],
    )

    settings = get_settings()
    landing_key = f"{p['s3_landing_prefix']}sqs_feed+1.csv"
    csv_bytes = (
        "FNAME,LNAME,ADDR1,CITY,ST,ZIP\n"
        "Alice,Smith,500 CONGRESS AVE,AUSTIN,TX,78701\n"
    ).encode("utf-8")
    memory_storage.put_bytes(settings.s3_bucket_landing, landing_key, csv_bytes)

    s3_event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": settings.s3_bucket_landing},
                    "object": {"key": f"{p['s3_landing_prefix']}sqs_feed%2B1.csv"},
                }
            }
        ]
    }
    fake_sqs = FakeSqsClient([{"ReceiptHandle": "rh-1", "Body": json.dumps(s3_event)}])
    runs = consume_sqs_intake_events(
        db_session,
        queue_url="https://sqs.ap-southeast-2.amazonaws.com/123/marketflow-dev-s3-intake-events",
        sqs_client=fake_sqs,
        storage=memory_storage,
    )
    assert len(runs) == 1
    assert runs[0].total_mailable == 1
    assert fake_sqs.deleted == ["rh-1"]
    assert len(notifier.emails) == 2

    # Duplicate event for same file content is skipped and still deleted from SQS
    dup_sqs = FakeSqsClient([{"ReceiptHandle": "rh-2", "Body": json.dumps(s3_event)}])
    dup_runs = consume_sqs_intake_events(
        db_session,
        queue_url="https://sqs.ap-southeast-2.amazonaws.com/123/marketflow-dev-s3-intake-events",
        sqs_client=dup_sqs,
        storage=memory_storage,
    )
    assert dup_runs == []
    assert dup_sqs.deleted == ["rh-2"]
    assert db_session.query(AuditLog).filter(AuditLog.action == "DUPLICATE_FILE_SKIPPED").count() == 1
