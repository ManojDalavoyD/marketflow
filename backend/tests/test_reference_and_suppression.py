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
from app.models.approval import ApprovalRequest  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.reference import AddressReference, MoversReference, ReferenceDataset  # noqa: F401
from app.models.suppression import StateProductExclusion, SuppressionEntry, SuppressionList  # noqa: F401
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


def test_upload_address_and_movers_reference_datasets(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    token = _login(client, "ops@lbg.com")

    addr_res = client.post(
        "/api/v1/reference/addresses?name=CASS_Ref_v1",
        headers={"Authorization": f"Bearer {token}"},
        json=[
            {
                "std_address_line_1": "123 N MAIN ST",
                "std_city": "SPRINGFIELD",
                "std_state": "IL",
                "zip5": "62701",
                "zip4": "1001",
                "is_multi_unit": True,
                "valid_units": ["APT 4B", "APT 5A"],
            }
        ],
    )
    assert addr_res.status_code == 201
    assert addr_res.json()["version"] == 1
    assert addr_res.json()["record_count"] == 1

    movers_res = client.post(
        "/api/v1/reference/movers?name=NCOA_Movers_v1",
        headers={"Authorization": f"Bearer {token}"},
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
                "new_zip4": "2200",
                "move_date": date(2026, 5, 1).isoformat(),
            }
        ],
    )
    assert movers_res.status_code == 201
    assert movers_res.json()["dataset_type"] == "MOVERS_NCOA"


def test_suppression_list_maker_checker_and_state_exclusions(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "analyst@lbg.com", RoleEnum.ANALYST)
    _seed_user(db_session, "ops@lbg.com", RoleEnum.DATA_OPS)
    maker_token = _login(client, "analyst@lbg.com")
    checker_token = _login(client, "ops@lbg.com")

    supp_res = client.post(
        "/api/v1/suppression/lists",
        headers={"Authorization": f"Bearer {maker_token}"},
        json={
            "list_type": "DECEASED",
            "name": "Weekly Deceased File",
            "entries": [
                {
                    "std_first_name": "JANE",
                    "std_last_name": "DOE",
                    "std_address_line_1": "99 ELM ST",
                    "zip5": "60601",
                    "reason_detail": "SSA DMF",
                }
            ],
        },
    )
    assert supp_res.status_code == 201
    assert supp_res.json()["status"] == "PENDING_APPROVAL"

    # Checker approves suppression upload
    approvals = client.get(
        "/api/v1/approvals?status_filter=PENDING",
        headers={"Authorization": f"Bearer {checker_token}"},
    ).json()
    assert len(approvals) == 1
    decide = client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/decide",
        headers={"Authorization": f"Bearer {checker_token}"},
        json={"approve": True, "comment": "Approved deceased list"},
    )
    assert decide.status_code == 200

    lists = client.get(
        "/api/v1/suppression/lists",
        headers={"Authorization": f"Bearer {maker_token}"},
    ).json()
    assert lists[0]["status"] == "ACTIVE"

    excl_res = client.post(
        "/api/v1/suppression/exclusions",
        headers={"Authorization": f"Bearer {checker_token}"},
        json={
            "product_code": "TERM_LIFE_A",
            "excluded_state": "NY",
            "reason": "Product not filed in NY",
        },
    )
    assert excl_res.status_code == 201
    assert excl_res.json()["excluded_state"] == "NY"


def test_product_scoped_suppression_allows_cross_sell(db_session: Session) -> None:
    from app.models.suppression import (
        SuppressionListTypeEnum,
        SuppressionStatusEnum,
    )
    from app.services.run_service import _load_active_suppression_map

    maker = _seed_user(db_session, "maker2@lbg.com", RoleEnum.DATA_OPS)
    global_dnm = SuppressionList(
        list_type=SuppressionListTypeEnum.DO_NOT_MAIL,
        version=1,
        name="Global DNM",
        product_code=None,
        status=SuppressionStatusEnum.ACTIVE,
        record_count=1,
        uploaded_by_user_id=maker.id,
    )
    term_existing = SuppressionList(
        list_type=SuppressionListTypeEnum.EXISTING_CUSTOMER,
        version=1,
        name="Term Life Holders",
        product_code="TERM_LIFE",
        status=SuppressionStatusEnum.ACTIVE,
        record_count=1,
        uploaded_by_user_id=maker.id,
    )
    db_session.add_all([global_dnm, term_existing])
    db_session.flush()
    db_session.add_all(
        [
            SuppressionEntry(
                list_id=global_dnm.id,
                match_key="JANE|DOE|99 ELM ST|60601",
                std_first_name="JANE",
                std_last_name="DOE",
                std_address_line_1="99 ELM ST",
                zip5="60601",
            ),
            SuppressionEntry(
                list_id=term_existing.id,
                match_key="ELENA|REYES|4200 SUNSET BLVD STE 300|90028",
                std_first_name="ELENA",
                std_last_name="REYES",
                std_address_line_1="4200 SUNSET BLVD STE 300",
                zip5="90028",
            ),
        ]
    )
    db_session.commit()

    term_map = _load_active_suppression_map(db_session, product_code="TERM_LIFE")
    assert "JANE|DOE|99 ELM ST|60601" in term_map
    assert term_map["ELENA|REYES|4200 SUNSET BLVD STE 300|90028"] == "SUPP_EXISTING_CUSTOMER"

    whole_life_map = _load_active_suppression_map(db_session, product_code="WHOLE_LIFE")
    assert "JANE|DOE|99 ELM ST|60601" in whole_life_map
    assert "ELENA|REYES|4200 SUNSET BLVD STE 300|90028" not in whole_life_map

    # Job-level toggle off for existing customers still keeps global DO_NOT_MAIL active
    no_existing_map = _load_active_suppression_map(
        db_session, product_code="TERM_LIFE", suppress_existing_customers=False
    )
    assert "JANE|DOE|99 ELM ST|60601" in no_existing_map
    assert "ELENA|REYES|4200 SUNSET BLVD STE 300|90028" not in no_existing_map


def test_bulk_suppression_csv_upload_endpoint(
    client: TestClient,
    db_session: Session,
) -> None:
    _seed_user(db_session, "bulkops@lbg.com", RoleEnum.DATA_OPS)
    token = _login(client, "bulkops@lbg.com")

    csv_bytes = (
        b"FIRST,LAST,ADDRESS,ZIP5,REASON\n"
        b"ALICE,WALKER,100 MAIN ST,60601,Opt out\n"
        b"BOB,STONE,200 OAK AVE,62701,Deceased\n"
    )
    res = client.post(
        "/api/v1/suppression/lists/upload",
        headers={"Authorization": f"Bearer {token}"},
        data={"list_type": "DO_NOT_MAIL", "name": "Bulk DNM Oct", "product_code": "TERM_LIFE"},
        files={"file": ("dnm_bulk.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["record_count"] == 2
    assert body["product_code"] == "TERM_LIFE"
    assert body["status"] == "PENDING_APPROVAL"


def test_sync_suppression_from_acxiom_and_crm_rds(
    client: TestClient,
    db_session: Session,
) -> None:
    from app.models.suppression import (
        AcxiomSuppressionFeed,
        CrmCustomerFeed,
        SuppressionListTypeEnum,
    )

    _seed_user(db_session, "syncops@lbg.com", RoleEnum.DATA_OPS)
    db_session.add(
        AcxiomSuppressionFeed(
            list_type=SuppressionListTypeEnum.DECEASED,
            std_first_name="ARTHUR",
            std_last_name="PENDLETON",
            std_address_line_1="1600 PENNSYLVANIA AVE NW",
            zip5="20500",
            reason_detail="Acxiom DMF",
        )
    )
    db_session.add(
        CrmCustomerFeed(
            list_type=SuppressionListTypeEnum.EXISTING_CUSTOMER,
            product_code="TERM_LIFE",
            std_first_name="ELENA",
            std_last_name="REYES",
            std_address_line_1="4200 SUNSET BLVD STE 300",
            zip5="90028",
            reason_detail="LBG CRM Policy",
        )
    )
    db_session.commit()

    token = _login(client, "syncops@lbg.com")
    acxiom_res = client.post(
        "/api/v1/suppression/sync-source",
        headers={"Authorization": f"Bearer {token}"},
        data={"list_type": "DECEASED", "name": "Acxiom Deceased Sync"},
    )
    assert acxiom_res.status_code == 201
    assert acxiom_res.json()["source_system"] == "ACXIOM_VENDOR"
    assert acxiom_res.json()["record_count"] == 1

    crm_res = client.post(
        "/api/v1/suppression/sync-source",
        headers={"Authorization": f"Bearer {token}"},
        data={"list_type": "EXISTING_CUSTOMER", "name": "CRM Term Life", "product_code": "TERM_LIFE"},
    )
    assert crm_res.status_code == 201
    assert crm_res.json()["source_system"] == "LBG_CRM"
    assert crm_res.json()["product_code"] == "TERM_LIFE"


def test_multi_job_only_suppression_db_and_csv_isolated_to_run(
    client: TestClient,
    db_session: Session,
) -> None:
    import json
    from datetime import date

    from app.models.partner import Partner, PartnerLayout
    from app.models.reference import (
        ReferenceDatasetStatusEnum,
        ReferenceDatasetTypeEnum,
    )
    from app.models.rules import RuleSet, RuleSetStatusEnum
    from app.models.suppression import CrmCustomerFeed, SuppressionListTypeEnum

    user = _seed_user(db_session, "jobsupp@lbg.com", RoleEnum.DATA_OPS)
    partner = Partner(
        code="BANK_JOBSUPP",
        name="Job Supp Bank",
        contact_email="ops@bank.com",
        s3_landing_prefix="landing/bank_jobsupp/",
    )
    db_session.add(partner)
    db_session.flush()
    db_session.add(
        PartnerLayout(
            partner_id=partner.id,
            name="Standard",
            version=1,
            is_active=True,
            created_by_user_id=user.id,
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
        )
    )
    db_session.add(
        RuleSet(
            name="Permissive Rules",
            version=1,
            effective_from=date(2025, 1, 1),
            status=RuleSetStatusEnum.ACTIVE,
            config={"min_age": 18, "max_age": 90, "required_fields": ["first_name", "last_name", "address_line_1", "city", "state", "zip", "dob"]},
            created_by_user_id=user.id,
        )
    )
    ref_ds = ReferenceDataset(
        dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
        version=1,
        name="Test CASS",
        record_count=3,
        status=ReferenceDatasetStatusEnum.ACTIVE,
        uploaded_by_user_id=user.id,
    )
    db_session.add(ref_ds)
    db_session.flush()
    db_session.add_all(
        [
            AddressReference(
                dataset_id=ref_ds.id,
                std_address_line_1="789 PINE RD",
                std_city="CHICAGO",
                std_state="IL",
                zip5="60601",
                zip4="1001",
            ),
            AddressReference(
                dataset_id=ref_ds.id,
                std_address_line_1="100 OAK ST",
                std_city="CHICAGO",
                std_state="IL",
                zip5="60602",
                zip4="1002",
            ),
            AddressReference(
                dataset_id=ref_ds.id,
                std_address_line_1="200 MAPLE AVE",
                std_city="CHICAGO",
                std_state="IL",
                zip5="60603",
                zip4="1003",
            ),
        ]
    )
    db_session.add(
        CrmCustomerFeed(
            list_type=SuppressionListTypeEnum.EXISTING_CUSTOMER,
            product_code="TERM_LIFE",
            std_first_name="MARY",
            std_last_name="JONES",
            std_address_line_1="789 PINE RD",
            zip5="60601",
            reason_detail="CRM Existing Policy",
        )
    )
    db_session.commit()

    token = _login(client, "jobsupp@lbg.com")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Job-only DB pull (EXISTING_CUSTOMER)
    db_supp_res = client.post(
        "/api/v1/suppression/job-only",
        headers=headers,
        data={
            "list_type": "EXISTING_CUSTOMER",
            "name": "Job CRM Pull",
            "source_mode": "database",
            "product_code": "TERM_LIFE",
        },
    )
    assert db_supp_res.status_code == 201
    assert db_supp_res.json()["status"] == "ARCHIVED"
    assert db_supp_res.json()["record_count"] == 1

    # 2. Job-only CSV upload (PRIOR_RESPONDER)
    supp_csv = b"FIRST_NAME,LAST_NAME,ADDRESS_LINE_1,ZIP5\nBOB,MILLER,100 OAK ST,60602\n"
    csv_supp_res = client.post(
        "/api/v1/suppression/job-only",
        headers=headers,
        data={
            "list_type": "PRIOR_RESPONDER",
            "name": "Job Responder CSV",
            "source_mode": "csv",
            "product_code": "TERM_LIFE",
        },
        files={"file": ("resp.csv", supp_csv, "text/csv")},
    )
    assert csv_supp_res.status_code == 201
    assert csv_supp_res.json()["status"] == "ARCHIVED"
    assert csv_supp_res.json()["record_count"] == 1

    lead_csv = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"1,Mary,Jones,789 Pine Road,Chicago,IL,60601,1985-03-15\n"
        b"2,Bob,Miller,100 Oak Street,Chicago,IL,60602,1982-04-20\n"
        b"3,Alice,Clark,200 Maple Avenue,Chicago,IL,60603,1988-06-10\n"
    )

    # Run 1 attaches both job-only suppression lists -> 2 suppressed, 1 mailable
    run1_res = client.post(
        "/api/v1/runs/upload",
        headers=headers,
        data={
            "partner_id": str(partner.id),
            "campaign_code": "CAMP_JOB_1",
            "product_code": "TERM_LIFE",
            "received_date": date.today().isoformat(),
            "job_suppression_list_ids_json": json.dumps([db_supp_res.json()["id"], csv_supp_res.json()["id"]]),
        },
        files={"file": ("leads.csv", lead_csv, "text/csv")},
    )
    assert run1_res.status_code == 201
    assert set(run1_res.json()["job_suppression_list_ids"]) == {
        db_supp_res.json()["id"],
        csv_supp_res.json()["id"],
    }
    assert run1_res.json()["total_mailable"] == 1

    # Run 2 does NOT attach them -> job-only lists are isolated and do NOT suppress Run 2
    run2_res = client.post(
        "/api/v1/runs/upload",
        headers=headers,
        data={
            "partner_id": str(partner.id),
            "campaign_code": "CAMP_JOB_2",
            "product_code": "TERM_LIFE",
            "received_date": date.today().isoformat(),
        },
        files={"file": ("leads2.csv", lead_csv, "text/csv")},
    )
    assert run2_res.status_code == 201
    assert run2_res.json()["total_mailable"] == 3
