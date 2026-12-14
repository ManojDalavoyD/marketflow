from datetime import date

from sqlalchemy import inspect, text

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import AcxiomSessionLocal, SessionLocal, acxiom_engine, engine

# Import all ORM models so Base.metadata registers every table cleanly
from app.models.approval import ApprovalRequest  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.campaign import Campaign, CampaignMailedPool, CampaignStatusEnum  # noqa: F401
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
from app.models.suppression import (
    AcxiomSuppressionFeed,
    CrmCustomerFeed,
    StateProductExclusion,
    SuppressionEntry,
    SuppressionList,
    SuppressionListTypeEnum,
    SuppressionStatusEnum,
)
from app.models.user import RoleEnum, User
from app.models.widgets import (  # noqa: F401
    ArchivedVersionRecord,
    IntakeCheck,
    PartnerCsiFlag,
    PartnerPipeline,
    WidgetDefinition,
)
from app.services.rules_service import DEFAULT_RULE_CONFIG
from app.services.widget_service import seed_widgets_and_pipelines


def init_db() -> None:
    """Create Company & Acxiom Vendor database tables and apply additive migrations."""
    Base.metadata.create_all(bind=engine)
    if acxiom_engine is not engine:
        if acxiom_engine.dialect.name == "postgresql":
            db_name = acxiom_engine.url.database
            if db_name:
                with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                    exists = conn.execute(
                        text("SELECT 1 FROM pg_database WHERE datname = :name"),
                        {"name": db_name},
                    ).scalar()
                    if not exists:
                        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        acxiom_tables = [
            AcxiomSuppressionFeed.__table__,
            ReferenceDataset.__table__,
            AddressReference.__table__,
            MoversReference.__table__,
        ]
        Base.metadata.create_all(bind=acxiom_engine, tables=acxiom_tables)
    inspector = inspect(engine)
    if "suppression_lists" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("suppression_lists")}
        with engine.begin() as conn:
            if "product_code" not in cols:
                conn.execute(text("ALTER TABLE suppression_lists ADD COLUMN product_code VARCHAR(64)"))
            if "source_system" not in cols:
                conn.execute(
                    text("ALTER TABLE suppression_lists ADD COLUMN source_system VARCHAR(64) NOT NULL DEFAULT 'MANUAL_CSV'")
                )
    if "runs" in inspector.get_table_names():
        run_cols = {c["name"] for c in inspector.get_columns("runs")}
        with engine.begin() as conn:
            if "suppress_existing_customers" not in run_cols:
                conn.execute(text("ALTER TABLE runs ADD COLUMN suppress_existing_customers BOOLEAN NOT NULL DEFAULT TRUE"))
            if "suppress_prior_responders" not in run_cols:
                conn.execute(text("ALTER TABLE runs ADD COLUMN suppress_prior_responders BOOLEAN NOT NULL DEFAULT TRUE"))
            if "job_suppression_list_id" not in run_cols:
                conn.execute(text("ALTER TABLE runs ADD COLUMN job_suppression_list_id INTEGER"))
            if "job_suppression_list_ids" not in run_cols:
                conn.execute(text("ALTER TABLE runs ADD COLUMN job_suppression_list_ids JSON NOT NULL DEFAULT '[]'"))
            if "campaign_id" not in run_cols:
                conn.execute(text("ALTER TABLE runs ADD COLUMN campaign_id INTEGER"))
            if "pipeline_id" not in run_cols:
                conn.execute(text("ALTER TABLE runs ADD COLUMN pipeline_id INTEGER"))
    if "state_product_exclusions" in inspector.get_table_names():
        excl_cols = {c["name"] for c in inspector.get_columns("state_product_exclusions")}
        with engine.begin() as conn:
            if "valid_until" not in excl_cols:
                conn.execute(text("ALTER TABLE state_product_exclusions ADD COLUMN valid_until DATE"))
    if "campaigns" in inspector.get_table_names():
        camp_cols = {c["name"] for c in inspector.get_columns("campaigns")}
        with engine.begin() as conn:
            if "offer_code" not in camp_cols:
                conn.execute(text("ALTER TABLE campaigns ADD COLUMN offer_code VARCHAR(64)"))
            if "spoken_key" not in camp_cols:
                conn.execute(text("ALTER TABLE campaigns ADD COLUMN spoken_key VARCHAR(64)"))
    if "campaign_mailed_pool" in inspector.get_table_names():
        pool_cols = {c["name"] for c in inspector.get_columns("campaign_mailed_pool")}
        with engine.begin() as conn:
            if "offer_code" not in pool_cols:
                conn.execute(text("ALTER TABLE campaign_mailed_pool ADD COLUMN offer_code VARCHAR(64)"))
            if "spoken_key" not in pool_cols:
                conn.execute(text("ALTER TABLE campaign_mailed_pool ADD COLUMN spoken_key VARCHAR(64)"))
    if "intake_checks" in inspector.get_table_names():
        intake_cols = {c["name"] for c in inspector.get_columns("intake_checks")}
        with engine.begin() as conn:
            if "configured_name" not in intake_cols:
                conn.execute(text("ALTER TABLE intake_checks ADD COLUMN configured_name VARCHAR(128)"))
            if "expires_at" not in intake_cols:
                conn.execute(text("ALTER TABLE intake_checks ADD COLUMN expires_at TIMESTAMP"))
            if "is_configured_ready" not in intake_cols:
                conn.execute(
                    text("ALTER TABLE intake_checks ADD COLUMN is_configured_ready BOOLEAN NOT NULL DEFAULT TRUE")
                )
    if "partners" in inspector.get_table_names():
        partner_cols = {c["name"] for c in inspector.get_columns("partners")}
        with engine.begin() as conn:
            if "default_pipeline_id" not in partner_cols:
                conn.execute(text("ALTER TABLE partners ADD COLUMN default_pipeline_id INTEGER"))


def seed_initial_data() -> None:
    """Seed initial enterprise users, partner, layout, baseline rules, and US CASS/NCOA reference tables."""
    from app.core.config import get_settings

    settings = get_settings()
    if settings.app_env.lower() == "prod" and not settings.allow_demo_seed:
        return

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
                contact_email="dalavoymanoj610@gmail.com",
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

        acxiom_db = AcxiomSessionLocal() if acxiom_engine is not engine else db
        try:
            admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
            admin_id = admin.id if admin else 1
            _seed_us_postal_reference_data(acxiom_db, admin_id=admin_id)
            _seed_baseline_suppression_data(db, acxiom_db)
        finally:
            if acxiom_db is not db:
                acxiom_db.close()
    finally:
        db.close()


def _seed_us_postal_reference_data(acxiom_db, *, admin_id: int = 1) -> None:
    """Seed baseline US CASS & NCOALink reference datasets in Acxiom RDS if none exist."""
    if acxiom_db.query(ReferenceDataset).count() > 0:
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
        uploaded_by_user_id=admin_id,
    )
    acxiom_db.add(cass_ds)
    acxiom_db.flush()
    for addr, city, state, zip5, zip4, multi, units in cass_rows:
        acxiom_db.add(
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
        uploaded_by_user_id=admin_id,
    )
    acxiom_db.add(ncoa_ds)
    acxiom_db.flush()
    for fn, ln, old_addr, old_zip, new_addr, new_city, new_st, new_z5, new_z4, mdate in ncoa_rows:
        acxiom_db.add(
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
    acxiom_db.commit()


def _seed_baseline_suppression_data(db, acxiom_db=None) -> None:
    """Seed baseline suppression lists, Acxiom Vendor feed (DO_NOT_MAIL/DECEASED), and LBG CRM feed."""
    vendor_db = acxiom_db if acxiom_db is not None else db
    admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
    if admin is None:
        return

    if db.query(SuppressionList).count() == 0:
        baseline_lists = [
            (
                SuppressionListTypeEnum.DO_NOT_MAIL,
                "DMA & Internal Opt-Out Registry v1",
                None,
                [("JANE", "DOE", "99 ELM ST", "60601", "Consumer mail opt-out")],
            ),
            (
                SuppressionListTypeEnum.DECEASED,
                "SSA Death Master File Feed v1",
                None,
                [("ARTHUR", "PENDLETON", "1600 PENNSYLVANIA AVE NW", "20500", "SSA DMF match")],
            ),
            (
                SuppressionListTypeEnum.EXISTING_CUSTOMER,
                "Active TERM_LIFE Policyholders v1",
                "TERM_LIFE",
                [("ELENA", "REYES", "4200 SUNSET BLVD STE 300", "90028", "Active TERM_LIFE policyholder")],
            ),
            (
                SuppressionListTypeEnum.PRIOR_RESPONDER,
                "90-Day Prior Responders (TERM_LIFE) v1",
                "TERM_LIFE",
                [("ROBERT", "MILLER", "200 WOODWARD AVE", "48226", "Responded within 90 days")],
            ),
        ]
        for ltype, name, prod, entries in baseline_lists:
            sl = SuppressionList(
                list_type=ltype,
                version=1,
                name=name,
                product_code=prod,
                status=SuppressionStatusEnum.ACTIVE,
                record_count=len(entries),
                uploaded_by_user_id=admin.id,
            )
            db.add(sl)
            db.flush()
            for fn, ln, addr, zip5, reason in entries:
                db.add(
                    SuppressionEntry(
                        list_id=sl.id,
                        match_key=f"{fn}|{ln}|{addr}|{zip5}",
                        std_first_name=fn,
                        std_last_name=ln,
                        std_address_line_1=addr,
                        zip5=zip5,
                        reason_detail=reason,
                    )
                )

    if db.query(StateProductExclusion).count() == 0:
        db.add(
            StateProductExclusion(
                product_code="TERM_LIFE_A",
                excluded_state="NY",
                reason="Product not filed with NY Department of Financial Services",
                is_active=True,
                created_by_user_id=admin.id,
            )
        )

    if vendor_db.query(AcxiomSuppressionFeed).count() == 0:
        vendor_db.add_all(
            [
                AcxiomSuppressionFeed(
                    list_type=SuppressionListTypeEnum.DO_NOT_MAIL,
                    std_first_name="JANE",
                    std_last_name="DOE",
                    std_address_line_1="99 ELM ST",
                    zip5="60601",
                    reason_detail="Acxiom DMA Opt-Out Feed",
                ),
                AcxiomSuppressionFeed(
                    list_type=SuppressionListTypeEnum.DECEASED,
                    std_first_name="ARTHUR",
                    std_last_name="PENDLETON",
                    std_address_line_1="1600 PENNSYLVANIA AVE NW",
                    zip5="20500",
                    reason_detail="Acxiom SSA Death Master File",
                ),
            ]
        )
        vendor_db.commit()

    if db.query(CrmCustomerFeed).count() == 0:
        db.add_all(
            [
                CrmCustomerFeed(
                    list_type=SuppressionListTypeEnum.EXISTING_CUSTOMER,
                    product_code="TERM_LIFE",
                    std_first_name="ELENA",
                    std_last_name="REYES",
                    std_address_line_1="4200 SUNSET BLVD STE 300",
                    zip5="90028",
                    reason_detail="LBG CRM Active Policy #TL-90812",
                ),
                CrmCustomerFeed(
                    list_type=SuppressionListTypeEnum.PRIOR_RESPONDER,
                    product_code="TERM_LIFE",
                    std_first_name="ROBERT",
                    std_last_name="MILLER",
                    std_address_line_1="200 WOODWARD AVE",
                    zip5="48226",
                    reason_detail="LBG CRM Recent Quote Response",
                ),
            ]
        )
    if db.query(Campaign).count() == 0:
        admin_user = db.query(User).filter_by(role=RoleEnum.ADMIN).first()
        if admin_user is not None:
            db.add_all(
                [
                    Campaign(
                        campaign_code="CAMP2026_Q4",
                        name="Q4 Term Life Acquisition",
                        product_code="TERM_LIFE",
                        target_mail_volume=50000,
                        budget_usd=32500.0,
                        cost_per_piece_usd=0.65,
                        control_holdout_pct=5.0,
                        allowed_states=[],
                        status=CampaignStatusEnum.ACTIVE,
                        created_by_user_id=admin_user.id,
                    ),
                    Campaign(
                        campaign_code="AUTO_Q1_2027",
                        name="Q1 Auto Insurance Cross-Sell",
                        product_code="AUTO_INSURANCE",
                        target_mail_volume=25000,
                        budget_usd=16250.0,
                        cost_per_piece_usd=0.65,
                        control_holdout_pct=10.0,
                        allowed_states=["IL", "TX", "OH", "PA", "FL", "CA", "WA", "CO"],
                        status=CampaignStatusEnum.ACTIVE,
                        created_by_user_id=admin_user.id,
                    ),
                ]
            )
    db.commit()
    seed_widgets_and_pipelines(db)
