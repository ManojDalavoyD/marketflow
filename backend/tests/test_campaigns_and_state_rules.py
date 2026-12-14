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
from app.models.partner import Partner, PartnerLayout
from app.models.reference import (
    AddressReference,
    ReferenceDataset,
    ReferenceDatasetStatusEnum,
    ReferenceDatasetTypeEnum,
)
from app.models.rules import RuleSet, RuleSetStatusEnum
from app.models.user import RoleEnum, User


@pytest.fixture()
def db_session() -> Session:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=eng)
    session = sessionmaker(bind=eng)()
    try:
        yield session
    finally:
        session.close()
        eng.dispose()


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_campaign_pooling_cross_wave_dedupe_cap_and_allowed_states(
    client: TestClient, db_session: Session
) -> None:
    admin = User(
        email="camp_admin@lbg.com",
        full_name="Campaign Admin",
        hashed_password=hash_password("StrongPass123!"),
        role=RoleEnum.ADMIN,
    )
    db_session.add(admin)
    db_session.flush()

    partner = Partner(
        code="BANK_CAMP",
        name="Campaign Bank",
        contact_email="ops@campbank.com",
        s3_landing_prefix="partners/camp/inbox/",
    )
    db_session.add(partner)
    db_session.flush()
    db_session.add(
        PartnerLayout(
            partner_id=partner.id,
            name="Standard",
            version=1,
            is_active=True,
            created_by_user_id=admin.id,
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
            name="Permissive",
            version=1,
            effective_from=date(2025, 1, 1),
            status=RuleSetStatusEnum.ACTIVE,
            config={
                "validation": {"min_age": 18, "max_age": 90},
                "deduplication": {"level": "household"},
            },
            created_by_user_id=admin.id,
        )
    )
    ds = ReferenceDataset(
        dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
        version=1,
        name="Camp CASS",
        record_count=3,
        status=ReferenceDatasetStatusEnum.ACTIVE,
        uploaded_by_user_id=admin.id,
    )
    db_session.add(ds)
    db_session.flush()
    db_session.add_all(
        [
            AddressReference(
                dataset_id=ds.id,
                std_address_line_1="100 MAIN ST",
                std_city="CHICAGO",
                std_state="IL",
                zip5="60601",
                zip4="1001",
            ),
            AddressReference(
                dataset_id=ds.id,
                std_address_line_1="200 SUNSET BLVD",
                std_city="LOS ANGELES",
                std_state="CA",
                zip5="90028",
                zip4="1002",
            ),
            AddressReference(
                dataset_id=ds.id,
                std_address_line_1="300 CONGRESS AVE",
                std_city="AUSTIN",
                std_state="TX",
                zip5="78701",
                zip4="1003",
            ),
        ]
    )
    db_session.commit()

    token = _login(client, "camp_admin@lbg.com")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create Campaign with target_mail_volume=2 and allowed_states=[IL, CA]
    camp_res = client.post(
        "/api/v1/campaigns",
        headers=headers,
        json={
            "campaign_code": "CAMP_POOL_TEST",
            "name": "Q1 Pool Test",
            "product_code": "TERM_LIFE",
            "target_mail_volume": 2,
            "allowed_states": ["IL", "CA"],
        },
    )
    assert camp_res.status_code == 201
    camp_id = camp_res.json()["id"]

    # 2. Wave 1: 3 valid rows (IL, CA, TX) -> TX excluded by allowed_states, IL & CA pooled (2/2)
    wave1_csv = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"1,Alice,Smith,100 Main St,Chicago,IL,60601,1985-01-01\n"
        b"2,Bob,Jones,200 Sunset Blvd,Los Angeles,CA,90028,1984-02-02\n"
        b"3,Carol,Lee,300 Congress Ave,Austin,TX,78701,1983-03-03\n"
    )
    w1_res = client.post(
        "/api/v1/runs/upload",
        headers=headers,
        data={
            "partner_id": str(partner.id),
            "campaign_code": "CAMP_POOL_TEST",
            "product_code": "TERM_LIFE",
            "received_date": date.today().isoformat(),
        },
        files={"file": ("wave1.csv", wave1_csv, "text/csv")},
    )
    assert w1_res.status_code == 201
    assert w1_res.json()["campaign_id"] == camp_id
    assert w1_res.json()["total_mailable"] == 2

    # 3. Verify Campaign Mail Pool stats + CSV export
    camps = client.get("/api/v1/campaigns", headers=headers).json()
    target_camp = next(c for c in camps if c["id"] == camp_id)
    assert target_camp["mailed_count"] == 2
    assert target_camp["remaining_volume"] == 0

    export_res = client.get(f"/api/v1/campaigns/{camp_id}/export", headers=headers)
    assert export_res.status_code == 200
    assert b"ALICE" in export_res.content
    assert b"BOB" in export_res.content

    # 4. Wave 2: repeat Alice + new IL lead -> Alice blocked by cross-wave pool, cap=0 -> 0 mailable
    wave2_csv = (
        b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        b"1,Alice,Smith,100 Main St,Chicago,IL,60601,1985-01-01\n"
        b"4,David,Kim,100 Main St,Chicago,IL,60601,1988-04-04\n"
    )
    w2_res = client.post(
        "/api/v1/runs/upload",
        headers=headers,
        data={
            "partner_id": str(partner.id),
            "campaign_code": "CAMP_POOL_TEST",
            "product_code": "TERM_LIFE",
            "received_date": date.today().isoformat(),
        },
        files={"file": ("wave2.csv", wave2_csv, "text/csv")},
    )
    assert w2_res.status_code == 201
    assert w2_res.json()["total_mailable"] == 0
