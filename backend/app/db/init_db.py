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
from app.models.reference import AddressReference, MoversReference, ReferenceDataset  # noqa: F401
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule  # noqa: F401
from app.models.run import RecordLineage, Run, RunStepMetric  # noqa: F401
from app.models.suppression import StateProductExclusion, SuppressionEntry, SuppressionList  # noqa: F401
from app.models.user import RoleEnum, User
from app.services.rules_service import DEFAULT_RULE_CONFIG


def init_db() -> None:
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)


def seed_initial_data() -> None:
    """Seed initial enterprise users, partner, layout, and baseline rules if DB is empty."""
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return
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
    finally:
        db.close()
