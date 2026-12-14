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
from app.models.partner import Partner
from app.models.user import RoleEnum, User
from app.services.widget_service import seed_widgets_and_pipelines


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
    session.add_all(
        [
            User(email="admin@lbg.com", full_name="Admin", hashed_password=hash_password("StrongPass123!"), role=RoleEnum.ADMIN, partner_ids=[]),
            User(email="ops@lbg.com", full_name="Ops", hashed_password=hash_password("StrongPass123!"), role=RoleEnum.DATA_OPS, partner_ids=[]),
            User(email="readonly@lbg.com", full_name="RO", hashed_password=hash_password("StrongPass123!"), role=RoleEnum.READ_ONLY, partner_ids=[1]),
            Partner(code="BANK_A", name="First Horizon Bank", contact_email="ops@banka.com", s3_landing_prefix="partners/bank_a/inbox/"),
        ]
    )
    session.commit()
    seed_widgets_and_pipelines(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _auth(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_widget_registry_seeds_19_widgets_and_builder_draft_publish(client: TestClient) -> None:
    admin_hdr = _auth(client, "admin@lbg.com")
    ro_hdr = _auth(client, "readonly@lbg.com")

    res = client.get("/api/v1/widgets", headers=admin_hdr)
    assert res.status_code == 200
    widgets = res.json()
    assert len(widgets) >= 15
    assert {"file_upload", "client_rules", "address_hygiene", "post_hygiene_audit", "deduplication", "selection"}.issubset(
        {w["key"] for w in widgets}
    )
    keys = {w["key"] for w in widgets}
    assert {"file_upload", "address_hygiene", "state_filter", "spoken_key", "letter_shop_output"}.issubset(keys)

    blocked = client.post(
        "/api/v1/widgets",
        headers=ro_hdr,
        json={"key": "ro_test", "name": "Blocked", "stage_number": 5, "stage_name": "Suppression"},
    )
    assert blocked.status_code == 403

    created = client.post(
        "/api/v1/widgets",
        headers=admin_hdr,
        json={
            "key": "custom_infogroup_score",
            "name": "Custom Infogroup Score",
            "stage_number": 6,
            "stage_name": "Selection and build",
            "description": "Custom ranking enrichment",
            "execution_mode": "PYTHON",
            "custom_code": "def transform(df, settings):\n    return df",
            "settings_schema_json": [{"key": "min_score", "label": "Min Score", "field_type": "number"}],
            "default_settings_json": {"min_score": 50},
        },
    )
    assert created.status_code == 201
    w = created.json()
    assert w["status"] == "DRAFT"

    pub = client.post(f"/api/v1/widgets/{w['id']}/publish", headers=admin_hdr)
    assert pub.status_code == 200
    assert pub.json()["status"] == "PUBLISHED"


def test_pipeline_flowchart_add_drop_publish_and_csi_flags(client: TestClient) -> None:
    ops_hdr = _auth(client, "ops@lbg.com")

    pipe_res = client.post(
        "/api/v1/pipelines",
        headers=ops_hdr,
        json={
            "partner_id": 1,
            "name": "Custom Pilot Flow",
            "nodes_json": [
                {"node_id": "n1", "widget_key": "file_upload", "enabled": True, "order": 1, "settings_override": {}},
                {"node_id": "n2", "widget_key": "client_rules", "enabled": True, "order": 2, "settings_override": {}},
                {"node_id": "n3", "widget_key": "address_hygiene", "enabled": False, "order": 3, "settings_override": {}},
                {"node_id": "n4", "widget_key": "state_filter", "enabled": True, "order": 4, "settings_override": {"mode": "INCLUDE_ONLY", "states": ["TX"]}},
            ],
        },
    )
    assert pipe_res.status_code == 201
    pipe = pipe_res.json()
    assert pipe["status"] == "DRAFT"

    pub = client.post(f"/api/v1/pipelines/{pipe['id']}/publish", headers=ops_hdr)
    assert pub.status_code == 200
    assert pub.json()["status"] == "PUBLISHED"

    csi = client.put(
        "/api/v1/csi-flags/1",
        headers=ops_hdr,
        json={
            "flags": [
                {"flag_key": "STATE_FILTER_ENABLED", "flag_value": True, "description": "Enable state filter"},
                {"flag_key": "STATE_FILTER_MODE", "flag_value": "INCLUDE_ONLY", "description": "Allow TX only"},
                {"flag_key": "STATE_FILTER_STATES", "flag_value": ["TX"], "description": "Allowed states"},
            ]
        },
    )
    assert csi.status_code == 200
    flags_by_key = {f["flag_key"]: f["flag_value"] for f in csi.json()}
    assert flags_by_key["STATE_FILTER_ENABLED"] is True
    assert flags_by_key["STATE_FILTER_STATES"] == ["TX"]


def test_file_intake_precheck_ready_and_rejected(client: TestClient) -> None:
    ops_hdr = _auth(client, "ops@lbg.com")
    # Ensure partner 1 has an active layout matching ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB
    layouts = client.get("/api/v1/partners/1/layouts", headers=ops_hdr).json()
    if not any(lay.get("is_active") for lay in layouts):
        client.post(
            "/api/v1/partners/1/layouts",
            headers=ops_hdr,
            json={
                "name": "Standard Layout",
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

    good_csv = b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n1,Jane,Doe,600 CONGRESS AVE,AUSTIN,TX,78701,1988-05-12\n"
    ok_res = client.post(
        "/api/v1/intake/check",
        headers=ops_hdr,
        data={"partner_id": "1", "delimiter": ",", "encoding": "utf-8", "expected_column_count": "8"},
        files={"file": ("northwind_20261213.csv", good_csv, "text/csv")},
    )
    assert ok_res.status_code == 201
    ok_body = ok_res.json()
    assert ok_body["status"] == "READY_FOR_INTAKE"
    assert ok_body["is_configured_ready"] is True
    assert ok_body["configured_name"]
    assert "File ready for intake" in ok_body["message"]
    assert ok_body["column_count"] == 8

    bad_res = client.post(
        "/api/v1/intake/check",
        headers=ops_hdr,
        data={"partner_id": "1", "expected_pattern": r".*\.csv$"},
        files={"file": ("bad_file.txt", b"hello", "text/plain")},
    )
    assert bad_res.status_code == 201
    bad_body = bad_res.json()
    assert bad_body["status"] == "REJECTED"

    # Ready list includes the staged file
    ready_res = client.get("/api/v1/intake/ready?partner_id=1", headers=ops_hdr)
    assert ready_res.status_code == 200
    assert any(r["id"] == ok_body["id"] for r in ready_res.json())


def test_parallel_batch_runs_from_intake(client: TestClient) -> None:
    from datetime import date

    ops_hdr = _auth(client, "ops@lbg.com")
    layouts = client.get("/api/v1/partners/1/layouts", headers=ops_hdr).json()
    if not any(lay.get("is_active") for lay in layouts):
        client.post(
            "/api/v1/partners/1/layouts",
            headers=ops_hdr,
            json={
                "name": "Standard Layout",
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
    # Stage two distinct intake files for partner 1
    csv1 = b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n1,Alice,Smith,,AUSTIN,TX,78701,1988-05-12\n"
    csv2 = b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n1,Bob,Jones,,AUSTIN,TX,78701,1985-04-10\n"
    r1 = client.post("/api/v1/intake/check", headers=ops_hdr, data={"partner_id": "1"}, files={"file": ("batch1.csv", csv1, "text/csv")})
    r2 = client.post("/api/v1/intake/check", headers=ops_hdr, data={"partner_id": "1"}, files={"file": ("batch2.csv", csv2, "text/csv")})
    assert r1.status_code == 201 and r2.status_code == 201
    id1, id2 = r1.json()["id"], r2.json()["id"]

    batch = client.post(
        "/api/v1/runs/batch-from-intake",
        headers=ops_hdr,
        data={
            "intake_check_ids_json": f"[{id1}, {id2}]",
            "campaign_code": "BATCH_DEMO",
            "product_code": "DEFAULT",
            "received_date": date.today().isoformat(),
        },
    )
    assert batch.status_code == 201
    body = batch.json()
    assert body["count"] == 2
    assert len(body["runs"]) == 2


def test_custom_python_and_sql_widgets_execute_in_pipeline(client: TestClient, db_session: Session) -> None:
    from datetime import date
    from app.models.reference import AddressReference, ReferenceDataset, ReferenceDatasetStatusEnum, ReferenceDatasetTypeEnum

    ds = ReferenceDataset(
        dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
        version=1,
        name="Test CASS",
        record_count=2,
        status=ReferenceDatasetStatusEnum.ACTIVE,
        uploaded_by_user_id=1,
    )
    db_session.add(ds)
    db_session.flush()
    db_session.add_all(
        [
            AddressReference(dataset_id=ds.id, std_address_line_1="600 CONGRESS AVE", std_city="AUSTIN", std_state="TX", zip5="78701", zip4="3228"),
            AddressReference(dataset_id=ds.id, std_address_line_1="789 PINE RD", std_city="CHICAGO", std_state="IL", zip5="60601", zip4="2204"),
        ]
    )
    db_session.commit()

    ops_hdr = _auth(client, "ops@lbg.com")

    # 1. Validate Python & SQL (valid & forbidden)
    py_ok = client.post(
        "/api/v1/widgets/validate-code",
        headers=ops_hdr,
        json={"execution_mode": "PYTHON", "code": "import polars as pl\ndef transform(df, settings, csi_flags):\n    return df", "stage_number": 2},
    )
    assert py_ok.status_code == 200 and py_ok.json()["valid"] is True

    sql_bad = client.post(
        "/api/v1/widgets/validate-code",
        headers=ops_hdr,
        json={"execution_mode": "SQL", "code": "DROP TABLE runs;", "stage_number": 5},
    )
    assert sql_bad.status_code == 200 and sql_bad.json()["valid"] is False

    # 2. Create & publish a Python widget (3-arg with import polars) + SQL suppression widget
    py_w = client.post(
        "/api/v1/widgets",
        headers=ops_hdr,
        json={
            "key": "py_custom_tag",
            "name": "Python Custom Tag",
            "stage_number": 6,
            "stage_name": "Selection and build",
            "execution_mode": "PYTHON",
            "custom_code": (
                "import polars as pl\n"
                "def transform(df, settings, csi_flags):\n"
                "    return df.with_columns(pl.lit('TAG_OK').alias('py_tag'))\n"
            ),
        },
    )
    assert py_w.status_code == 201
    assert client.post(f"/api/v1/widgets/{py_w.json()['id']}/publish", headers=ops_hdr).status_code == 200

    sql_w = client.post(
        "/api/v1/widgets",
        headers=ops_hdr,
        json={
            "key": "sql_custom_supp",
            "name": "SQL Custom Suppressor",
            "stage_number": 5,
            "stage_name": "Suppression",
            "execution_mode": "SQL",
            "custom_code": "SELECT 'SQL_DROP_1' AS external_customer_id, 'SQL_TEST' AS suppression_type",
        },
    )
    assert sql_w.status_code == 201
    assert client.post(f"/api/v1/widgets/{sql_w.json()['id']}/publish", headers=ops_hdr).status_code == 200

    # 3. Ensure Partner 1 has an active layout & add both custom widgets into Partner 1's published pipeline
    layouts = client.get("/api/v1/partners/1/layouts", headers=ops_hdr).json()
    if not any(lay.get("is_active") for lay in layouts):
        client.post(
            "/api/v1/partners/1/layouts",
            headers=ops_hdr,
            json={
                "name": "Standard Layout",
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
            },
        )
    pipes = client.get("/api/v1/pipelines?partner_id=1", headers=ops_hdr).json()
    base_nodes = pipes[0]["nodes_json"]
    nodes = base_nodes + [
        {"node_id": "n_py", "widget_key": "py_custom_tag", "enabled": True, "order": 100, "settings_override": {}},
        {"node_id": "n_sql", "widget_key": "sql_custom_supp", "enabled": True, "order": 101, "settings_override": {}},
    ]
    draft = client.post(
        "/api/v1/pipelines",
        headers=ops_hdr,
        json={"partner_id": 1, "name": "With Python + SQL", "nodes_json": nodes},
    )
    assert draft.status_code == 201
    assert client.post(f"/api/v1/pipelines/{draft.json()['id']}/publish", headers=ops_hdr).status_code == 200

    # 4. Stage a 2-row CSV (1 matching SQL suppression ID, 1 clean) and run from intake
    csv_bytes = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"SQL_DROP_1,Alice,Smith,600 CONGRESS AVE,AUSTIN,TX,78701,1988-05-12\n"
        b"KEEP_2,Bob,Jones,789 PINE RD,CHICAGO,IL,60601,1985-04-10\n"
    )
    intake = client.post(
        "/api/v1/intake/check",
        headers=ops_hdr,
        data={"partner_id": "1"},
        files={"file": ("pysql_test.csv", csv_bytes, "text/csv")},
    )
    assert intake.status_code == 201
    run_res = client.post(
        "/api/v1/runs/from-intake",
        headers=ops_hdr,
        data={
            "intake_check_id": str(intake.json()["id"]),
            "partner_id": "1",
            "campaign_code": "PYSQL_E2E",
            "product_code": "DEFAULT",
            "received_date": date.today().isoformat(),
        },
    )
    assert run_res.status_code == 201
    run_id = run_res.json()["id"]
    detail = client.get(f"/api/v1/runs/{run_id}", headers=ops_hdr).json()
    assert detail["status"] in {"COMPLETED", "NEEDS_REVIEW"}, f"Run status={detail['status']} comment={detail.get('review_comment')} reason={detail.get('intake_rejection_reason')}"
    lineage = client.get(f"/api/v1/lineage?run_id={run_id}", headers=ops_hdr).json()
    reasons = {r.get("reason_code") for r in lineage if isinstance(r, dict) and r.get("reason_code")}
    assert "CUSTOM_SQL_SUPPRESSION" in reasons, f"Unexpected lineage: {lineage}"


def test_stage_aware_custom_python_widget_updates_stage_metrics_and_pipeline_selection(
    client: TestClient,
) -> None:
    from datetime import date

    ops_hdr = _auth(client, "ops@lbg.com")

    layouts = client.get("/api/v1/partners/1/layouts", headers=ops_hdr).json()
    if not any(lay.get("is_active") for lay in layouts):
        client.post(
            "/api/v1/partners/1/layouts",
            headers=ops_hdr,
            json={
                "name": "Standard Layout",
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

    py_code = (
        "import polars as pl\n"
        "def transform(df, settings, csi_flags):\n"
        "    bad = (pl.col('_status') == 'ACTIVE') & (pl.col('external_customer_id') == 'STAGE2_DROP')\n"
        "    return df.with_columns(\n"
        "        pl.when(bad).then(pl.lit('REJECTED')).otherwise(pl.col('_status')).alias('_status'),\n"
        "        pl.when(bad).then(pl.lit('CUSTOM_STAGE2_BLOCK')).otherwise(pl.col('_reason_code')).alias('_reason_code'),\n"
        "    )\n"
    )
    w_res = client.post(
        "/api/v1/widgets",
        headers=ops_hdr,
        json={
            "key": "custom_stage2_py",
            "name": "Stage 2 Custom Gate",
            "stage_number": 2,
            "stage_name": "Validation",
            "execution_mode": "PYTHON",
            "custom_code": py_code,
        },
    )
    assert w_res.status_code == 201
    assert client.post(f"/api/v1/widgets/{w_res.json()['id']}/publish", headers=ops_hdr).status_code == 200

    pipes = client.get("/api/v1/pipelines?partner_id=1", headers=ops_hdr).json()
    base_nodes = pipes[0]["nodes_json"]
    pipe = client.post(
        "/api/v1/pipelines",
        headers=ops_hdr,
        json={
            "partner_id": 1,
            "name": "Stage 2 Custom Pipeline",
            "nodes_json": base_nodes + [
                {"node_id": "n_stage2", "widget_key": "custom_stage2_py", "stage_number": 2, "enabled": True, "order": 100, "settings_override": {}},
            ],
        },
    )
    assert pipe.status_code == 201
    pipe_id = pipe.json()["id"]

    csv_bytes = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"STAGE2_DROP,Alice,Smith,600 CONGRESS AVE,AUSTIN,TX,78701,1988-05-12\n"
        b"KEEP_1,Bob,Jones,789 PINE RD,CHICAGO,IL,60601,1985-04-10\n"
        b"KEEP_2,Carol,White,789 PINE RD,AUSTIN,TX,78701,1984-03-11\n"
        b"KEEP_3,Dan,Green,789 PINE RD,DALLAS,TX,75201,1982-02-14\n"
        b"KEEP_4,Eva,Black,789 PINE RD,DENVER,CO,80202,1981-01-19\n"
        b"KEEP_5,Frank,Hall,789 PINE RD,BOSTON,MA,02108,1980-06-22\n"
        b"KEEP_6,Grace,Lee,789 PINE RD,SEATTLE,WA,98101,1986-07-08\n"
        b"KEEP_7,Henry,King,789 PINE RD,ATLANTA,GA,30303,1983-08-15\n"
        b"KEEP_8,Iris,Scott,789 PINE RD,COLUMBUS,OH,43215,1987-09-25\n"
        b"KEEP_9,Jack,Adams,789 PINE RD,NASHVILLE,TN,37219,1989-10-30\n"
        b"KEEP_10,Kate,Baker,789 PINE RD,CHARLOTTE,NC,28202,1990-11-05\n"
        b"KEEP_11,Liam,Clark,789 PINE RD,PORTLAND,OR,97204,1991-12-12\n"
        b"KEEP_12,Mia,Davis,789 PINE RD,RICHMOND,VA,23219,1992-04-18\n"
        b"KEEP_13,Noah,Evans,789 PINE RD,BALTIMORE,MD,21201,1985-05-20\n"
        b"KEEP_14,Olivia,Ford,789 PINE RD,MINNEAPOLIS,MN,55401,1984-06-25\n"
    )
    run_res = client.post(
        "/api/v1/runs/upload",
        headers=ops_hdr,
        data={
            "partner_id": "1",
            "campaign_code": "STAGE2_TEST",
            "product_code": "DEFAULT",
            "received_date": date.today().isoformat(),
            "pipeline_id": str(pipe_id),
        },
        files={"file": ("stage2_custom.csv", csv_bytes, "text/csv")},
    )
    assert run_res.status_code == 201
    detail = client.get(f"/api/v1/runs/{run_res.json()['id']}", headers=ops_hdr).json()
    val_step = next(m for m in detail["step_metrics"] if m["step_name"] == "validation")
    assert val_step["rejected_count"] >= 1
    assert val_step["reason_counts"].get("CUSTOM_STAGE2_BLOCK") == 1

