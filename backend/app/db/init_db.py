from datetime import date

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine

# Import all ORM models so Base.metadata registers every table cleanly
from app.models.approval import ApprovalRequest  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.dbm import DbmJobReport  # noqa: F401
from app.models.ingestion import IngestedFile, RunSchedule  # noqa: F401
from app.models.partner import Partner, PartnerLayout  # noqa: F401
from app.models.reference import (
    AddressReference,
    MoversReference,
    ReferenceDataset,
    ReferenceDatasetStatusEnum,
    ReferenceDatasetTypeEnum,
)
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule  # noqa: F401
from app.models.run import RecordLineage, Run, RunStepMetric  # noqa: F401
from app.models.suppression import StateProductExclusion, SuppressionEntry, SuppressionList  # noqa: F401
from app.models.user import RoleEnum, User
from app.services.rules_service import DEFAULT_RULE_CONFIG


def init_db() -> None:
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)


def seed_initial_data() -> None:
    """Seed initial enterprise users, partner, layout, baseline rules, and US CASS/NCOA reference tables."""
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            users = [
                ("admin@lbg.com", "Priya Admin", RoleEnum.ADMIN, []),
                ("ops@lbg.com", "Alex DataOps", RoleEnum.DATA_OPS, []),
                ("analyst@lbg.com", "Priya Analyst", RoleEnum.ANALYST, [1]),
                ("readonly@lbg.com", "Audit Viewer", RoleEnum.READ_ONLY, [1]),
            ]
            for email, name, role, pids in users:
                db.add(
                    User(
                        email=email,
                        full_name=name,
                        hashed_password=hash_password("StrongPass123!"),
                        role=role,
                        partner_ids=pids,
                    )
                )
            db.flush()

            admin = db.query(User).filter_by(email="admin@lbg.com").first()
            partner = Partner(
                code="BANK_A",
                name="First Horizon Bank",
                contact_email="feeds@banka.com",
                s3_landing_prefix="partners/bank_a/inbox/",
                delivery_schedule_cron="0 6 * * 1",
            )
            db.add(partner)
            db.flush()

            db.add(
                PartnerLayout(
                    partner_id=partner.id,
                    version=1,
                    name="Bank A Standard CSV",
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
                name="LBG Baseline Rules v1",
                partner_id=None,
                effective_from=date(2026, 1, 1),
                status=RuleSetStatusEnum.ACTIVE,
                config=DEFAULT_RULE_CONFIG,
                created_by_user_id=admin.id,
            )
            rs.tolerances = [
                ToleranceRule(step_name="validation", metric_name="rejected_pct", warn_pct=3.0, stop_pct=7.0),
                ToleranceRule(step_name="postal_cass", metric_name="not_deliverable_pct", warn_pct=5.0, stop_pct=8.0),
                ToleranceRule(step_name="deduplication", metric_name="duplicate_pct", warn_pct=5.0, stop_pct=15.0),
                ToleranceRule(step_name="suppression", metric_name="suppressed_pct", warn_pct=20.0, stop_pct=40.0),
            ]
            db.add(rs)
            db.commit()

        _seed_us_postal_reference_data(db)
    finally:
        db.close()


def _seed_us_postal_reference_data(db) -> None:
    """Seed baseline US CASS & NCOALink reference datasets if none exist."""
    if db.query(ReferenceDataset).count() > 0:
        return
    admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
    if admin is None:
        return

    cass_rows = [
        ("123 N MAIN ST APT 4B", "SPRINGFIELD", "IL", "62701", "1001", True, ["APT 4B", "APT 4A"]),
        ("789 PINE RD", "CHICAGO", "IL", "60601", "2204", False, []),
        ("1450 LAKE SHORE DR APT 12C", "CHICAGO", "IL", "60611", "4412", True, ["APT 12C"]),
        ("500 BROADWAY", "NEW YORK", "NY", "10012", "3301", False, []),
        ("4200 SUNSET BLVD STE 300", "LOS ANGELES", "CA", "90028", "5501", True, ["STE 300"]),
        ("1600 PENNSYLVANIA AVE NW", "WASHINGTON", "DC", "20500", "0003", False, []),
        ("200 PEACHTREE ST NW", "ATLANTA", "GA", "30303", "1802", False, []),
        ("600 CONGRESS AVE", "AUSTIN", "TX", "78701", "3228", False, []),
        ("1100 BRICKELL AVE STE 500", "MIAMI", "FL", "33131", "3310", True, ["STE 500"]),
        ("400 PINE ST", "SEATTLE", "WA", "98101", "1604", False, []),
        ("1500 MARKET ST", "PHILADELPHIA", "PA", "19102", "2100", False, []),
        ("100 PUBLIC SQ", "CLEVELAND", "OH", "44113", "2201", False, []),
        ("200 WOODWARD AVE", "DETROIT", "MI", "48226", "3402", False, []),
        ("99 ELM ST", "CHICAGO", "IL", "60601", "1109", False, []),
    ]
    cass_ds = ReferenceDataset(
        dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
        version=1,
        name="USPS CASS Baseline v1",
        record_count=len(cass_rows),
        status=ReferenceDatasetStatusEnum.ACTIVE,
        uploaded_by_user_id=admin.id,
    )
    db.add(cass_ds)
    db.flush()
    for addr, city, state, zip5, zip4, multi, units in cass_rows:
        db.add(
            AddressReference(
                dataset_id=cass_ds.id,
                std_address_line_1=addr,
                std_city=city,
                std_state=state,
                zip5=zip5,
                zip4=zip4,
                is_multi_unit=multi,
                valid_units=units,
            )
        )

    ncoa_rows = [
        ("MARY", "JONES", "789 PINE RD", "60601", "1450 LAKE SHORE DR APT 12C", "CHICAGO", "IL", "60611", "4412", date(2026, 6, 15)),
        ("ROBERT", "MILLER", "100 PUBLIC SQ", "44113", "200 WOODWARD AVE", "DETROIT", "MI", "48226", "3402", date(2026, 8, 1)),
    ]
    ncoa_ds = ReferenceDataset(
        dataset_type=ReferenceDatasetTypeEnum.MOVERS_NCOA,
        version=1,
        name="USPS NCOALink Baseline v1",
        record_count=len(ncoa_rows),
        status=ReferenceDatasetStatusEnum.ACTIVE,
        uploaded_by_user_id=admin.id,
    )
    db.add(ncoa_ds)
    db.flush()
    for fn, ln, old_addr, old_zip, new_addr, new_city, new_st, new_z5, new_z4, mdate in ncoa_rows:
        db.add(
            MoversReference(
                dataset_id=ncoa_ds.id,
                std_first_name=fn,
                std_last_name=ln,
                old_std_address=old_addr,
                old_zip5=old_zip,
                new_address_line_1=new_addr,
                new_city=new_city,
                new_state=new_st,
                new_zip5=new_z5,
                new_zip4=new_z4,
                move_date=mdate,
            )
        )
    db.commit()
