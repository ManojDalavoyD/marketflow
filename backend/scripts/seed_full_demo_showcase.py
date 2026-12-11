"""Additive enterprise demo seeder: expands Partners, Users/RBAC, RuleSets, Campaigns, CRM/Acxiom, and executes real 7-stage Jobs for every bank."""

import sys
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from sqlalchemy import func

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import AcxiomSessionLocal, SessionLocal  # noqa: E402
from app.models.approval import ApprovalRequest, ApprovalStatusEnum, ApprovalTypeEnum  # noqa: E402
from app.models.campaign import Campaign, CampaignStatusEnum  # noqa: E402
from app.models.partner import Partner, PartnerLayout  # noqa: E402
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule  # noqa: E402
from app.models.run import Run  # noqa: E402
from app.models.suppression import (  # noqa: E402
    AcxiomSuppressionFeed,
    CrmCustomerFeed,
    StateProductExclusion,
    SuppressionListTypeEnum,
)
from app.models.user import RoleEnum, User  # noqa: E402
from app.services import notification_service  # noqa: E402
from app.services.rules_service import DEFAULT_RULE_CONFIG  # noqa: E402
from app.services.run_service import create_run_from_bytes, execute_pipeline_for_run  # noqa: E402
from app.services.storage import get_storage_backend  # noqa: E402

STANDARD_LAYOUT_MAP = {
    "ID": "external_customer_id",
    "FNAME": "first_name",
    "LNAME": "last_name",
    "ADDR1": "address_line_1",
    "CITY": "city",
    "ST": "state",
    "ZIP": "zip",
    "DOB": "dob",
}

BANK_SPECS = [
    ("JPMORGAN", "JPMorgan Chase & Co.", "dalavoymanoj610@gmail.com", "partners/jpmorgan/inbox/", "0 6 * * 1"),
    ("BOFA", "Bank of America", "dalavoymanoj610@gmail.com", "partners/bofa/inbox/", "0 7 * * 2"),
    ("WELLSFARGO", "Wells Fargo & Company", "dalavoymanoj610@gmail.com", "partners/wellsfargo/inbox/", "0 8 * * 3"),
    ("CITIBANK", "Citibank N.A.", "dalavoymanoj610@gmail.com", "partners/citibank/inbox/", "0 9 * * 4"),
    ("USBANK", "U.S. Bank National Association", "dalavoymanoj610@gmail.com", "partners/usbank/inbox/", "0 10 * * 5"),
    ("CAPITALONE", "Capital One Financial", "dalavoymanoj610@gmail.com", "partners/capitalone/inbox/", "0 11 * * 1"),
    ("PNC", "PNC Financial Services", "dalavoymanoj610@gmail.com", "partners/pnc/inbox/", "0 12 * * 2"),
    ("TRUIST", "Truist Financial Corp.", "dalavoymanoj610@gmail.com", "partners/truist/inbox/", "0 13 * * 3"),
    ("TDBANK", "TD Bank N.A.", "dalavoymanoj610@gmail.com", "partners/tdbank/inbox/", "0 14 * * 4"),
    ("ALLY", "Ally Financial Inc.", "dalavoymanoj610@gmail.com", "partners/ally/inbox/", "0 15 * * 5"),
]

CASS_ANCHOR_ROWS = [
    ("789 pine road", "AUSTIN", "Texas", "78701", "1984-05-14"),
    ("123 north main street apartment 4b", "DALLAS", "Texas", "75201", "1982-08-19"),
    ("1450 lake shore drive apartment 12c", "SAN FRANCISCO", "California", "94105", "1990-03-08"),
    ("789 pine road", "CHARLOTTE", "North Carolina", "28202", "1975-06-11"),
    ("123 north main street apartment 4b", "BOSTON", "Massachusetts", "02108", "1980-07-09"),
    ("1450 lake shore drive apartment 12c", "SEATTLE", "Washington", "98101", "1992-09-25"),
    ("789 pine road", "CHICAGO", "Illinois", "60601", "1986-04-03"),
    ("789 pine road", "DENVER", "Colorado", "80202", "1988-01-30"),
    ("789 pine road", "ATLANTA", "Georgia", "30303", "1987-02-28"),
    ("789 pine road", "COLUMBUS", "Ohio", "43215", "1983-10-14"),
    ("789 pine road", "INDIANAPOLIS", "Indiana", "46204", "1993-05-21"),
    ("789 pine road", "MINNEAPOLIS", "Minnesota", "55401", "1978-08-04"),
    ("789 pine road", "NASHVILLE", "Tennessee", "37219", "1994-06-30"),
    ("789 pine road", "RICHMOND", "Virginia", "23219", "1987-08-11"),
    ("789 pine road", "PORTLAND", "Oregon", "97204", "1984-11-29"),
    ("789 pine road", "BALTIMORE", "Maryland", "21201", "1979-12-05"),
]


def _build_bank_csv(fake: Faker, bank_code: str, *, dirty: bool = False) -> bytes:
    lines = ["ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB"]
    for i, (addr, city, st, z5, dob) in enumerate(CASS_ANCHOR_ROWS):
        fn = fake.first_name().upper()
        ln = fake.last_name().upper()
        lines.append(f"{bank_code}-{100 + i},{fn},{ln},{addr},{city},{st},{z5},{dob}")

    # NCOA mover (MARY JONES)
    lines.append(f"{bank_code}-M01,MARY,JONES,789 pine road,CHICAGO,Illinois,60601,1982-04-12")
    # Acxiom DNM (JANE DOE) & CRM Existing (ELENA REYES)
    lines.append(f"{bank_code}-S01,JANE,DOE,99 elm street,CHICAGO,Illinois,60601,1981-02-14")
    lines.append(f"{bank_code}-S02,ELENA,REYES,4200 sunset boulevard suite 300,LOS ANGELES,California,90028,1987-06-11")
    # Household duplicate pair
    lines.append(f"{bank_code}-D01,JOHN,SMITH,123 north main street apartment 4b,SPRINGFIELD,Illinois,62701,1975-03-10")
    lines.append(f"{bank_code}-D02,SARAH,SMITH,123 north main street apartment 4b,SPRINGFIELD,Illinois,62701,1988-07-22")

    if dirty:
        # Plant extra validation failures to intentionally trigger NEEDS_REVIEW
        lines.append(f"{bank_code}-E01,TEST,USER,789 pine road,ATLANTA,GA,30303,1985-04-12")
        lines.append(f"{bank_code}-E02,YOUNG,LEAD,789 pine road,DENVER,CO,80202,2016-05-14")
        lines.append(f"{bank_code}-E03,MISSING,ADDR,,DALLAS,TX,75201,1985-04-12")
        lines.append(f"{bank_code}-E04,BADZIP,USER,789 pine road,BOSTON,MA,00000,1985-04-12")

    return "\n".join(lines).encode("utf-8")


def main() -> None:
    fake = Faker("en_US")
    Faker.seed(20261211)

    # Avoid sending 15+ SES emails during bulk demo seeding
    notification_service.notify_dbm_and_partner = lambda *args, **kwargs: False

    db = SessionLocal()
    acx = AcxiomSessionLocal()
    store = get_storage_backend()
    settings = get_settings()

    try:
        admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
        assert admin is not None

        # 1. Ensure all 10 US Banks + Active Layouts + S3 Inbox folders exist
        partners_by_code: dict[str, Partner] = {}
        for code, name, email, prefix, cron in BANK_SPECS:
            p = db.query(Partner).filter_by(code=code).first()
            if p is None:
                p = Partner(
                    code=code,
                    name=name,
                    contact_email=email,
                    s3_landing_prefix=prefix,
                    sftp_folder=f"/inbox/{code.lower()}",
                    delivery_schedule_cron=cron,
                    is_active=True,
                )
                db.add(p)
                db.flush()
            partners_by_code[code] = p

            if db.query(PartnerLayout).filter_by(partner_id=p.id, is_active=True).count() == 0:
                db.add(
                    PartnerLayout(
                        partner_id=p.id,
                        version=1,
                        name=f"{name} Standard CSV",
                        file_format="csv",
                        column_map=STANDARD_LAYOUT_MAP,
                        mandatory_source_columns=["FNAME", "LNAME", "ADDR1", "CITY", "ST", "ZIP"],
                        is_active=True,
                        created_by_user_id=admin.id,
                    )
                )
            try:
                store.put_bytes(settings.s3_bucket_landing, prefix, b"", "application/x-directory")
            except Exception:
                pass
        db.commit()

        # 2. Seed rich RBAC Users with explicit Bank Assignments
        user_specs = [
            ("analyst.jpm@lbg.com", "Marcus Chen (JPM Analyst)", RoleEnum.ANALYST, ["JPMORGAN"], True),
            ("analyst.bofa@lbg.com", "Elena Vance (BofA Analyst)", RoleEnum.ANALYST, ["BOFA"], True),
            ("analyst.west@lbg.com", "Liam Brooks (Wells/Citi Analyst)", RoleEnum.ANALYST, ["WELLSFARGO", "CITIBANK"], True),
            ("analyst.midwest@lbg.com", "Sophia Patel (USBank/CapOne/PNC)", RoleEnum.ANALYST, ["USBANK", "CAPITALONE", "PNC"], True),
            ("analyst.east@lbg.com", "Noah Kim (Truist/TD/Ally)", RoleEnum.ANALYST, ["TRUIST", "TDBANK", "ALLY"], True),
            ("readonly.jpm@lbg.com", "Audit JPM Viewer", RoleEnum.READ_ONLY, ["JPMORGAN", "BOFA"], True),
            ("readonly.all@lbg.com", "Enterprise Compliance Auditor", RoleEnum.READ_ONLY, list(partners_by_code.keys()), True),
            ("ops.lead@lbg.com", "Maya Torres (Lead Data Ops)", RoleEnum.DATA_OPS, [], True),
            ("pending.analyst@lbg.com", "Pending Partner Analyst", RoleEnum.ANALYST, ["CAPITALONE"], False),
        ]
        # Also ensure default analyst@lbg.com & readonly@lbg.com map to valid existing partner IDs
        jpm_id = partners_by_code["JPMORGAN"].id
        bofa_id = partners_by_code["BOFA"].id
        for default_email, default_pids in [("analyst@lbg.com", [jpm_id, bofa_id]), ("readonly@lbg.com", [jpm_id])]:
            u = db.query(User).filter_by(email=default_email).first()
            if u is not None:
                u.partner_ids = default_pids

        created_users: list[tuple[str, str, list[str], bool]] = []
        for email, full_name, role, codes, active in user_specs:
            pids = [partners_by_code[c].id for c in codes if c in partners_by_code]
            existing = db.query(User).filter_by(email=email).first()
            if existing is None:
                db.add(
                    User(
                        email=email,
                        full_name=full_name,
                        hashed_password=hash_password("StrongPass123!"),
                        role=role,
                        partner_ids=pids,
                        is_active=active,
                    )
                )
            else:
                existing.partner_ids = pids
                existing.is_active = active
            created_users.append((email, role.value, codes, active))
        db.commit()

        # 3. Seed varied RuleSets (Active + Pending Approval) across presets & survivorship
        ruleset_specs = [
            (None, "Strict Household + 48m NCOA (Global v2)", RuleSetStatusEnum.ACTIVE, "household", "strict", "most_recent_then_most_complete", 48, False),
            (partners_by_code["CAPITALONE"].id, "Capital One Relaxed + Highest Propensity", RuleSetStatusEnum.ACTIVE, "household", "relaxed", "highest_propensity", 24, True),
            (partners_by_code["PNC"].id, "PNC Standard + Most Complete", RuleSetStatusEnum.ACTIVE, "household", "standard", "most_complete", 36, False),
            (partners_by_code["TRUIST"].id, "Truist Individual Strict (Pending)", RuleSetStatusEnum.PENDING_APPROVAL, "individual", "strict", "most_recent_then_most_complete", 18, True),
        ]
        for pid, rname, rstatus, d_lvl, preset, surv, ncoa_m, rej_unit in ruleset_specs:
            if db.query(RuleSet).filter_by(name=rname).first() is None:
                max_ver = db.query(func.max(RuleSet.version)).filter(RuleSet.partner_id == pid).scalar() or 0
                cfg = {
                    **DEFAULT_RULE_CONFIG,
                    "postal": {"ncoa_move_window_months": ncoa_m, "reject_missing_unit": rej_unit},
                    "deduplication": {
                        "level": d_lvl,
                        "match_key_preset": preset,
                        "match_key": DEFAULT_RULE_CONFIG["deduplication"]["match_key"],
                        "survivorship": surv,
                    },
                }
                rs = RuleSet(
                    version=max_ver + 1,
                    name=rname,
                    partner_id=pid,
                    effective_from=date.today(),
                    status=rstatus,
                    config=cfg,
                    created_by_user_id=admin.id,
                )
                rs.tolerances = [
                    ToleranceRule(step_name="validation", metric_name="rejected_pct", warn_pct=5.0, stop_pct=25.0),
                    ToleranceRule(step_name="postal_cass", metric_name="not_deliverable_pct", warn_pct=5.0, stop_pct=25.0),
                    ToleranceRule(step_name="deduplication", metric_name="duplicate_pct", warn_pct=5.0, stop_pct=25.0),
                    ToleranceRule(step_name="suppression", metric_name="suppressed_pct", warn_pct=20.0, stop_pct=45.0),
                ]
                db.add(rs)
                db.flush()
                if rstatus == RuleSetStatusEnum.PENDING_APPROVAL:
                    db.add(
                        ApprovalRequest(
                            request_type=ApprovalTypeEnum.RULE_CHANGE,
                            entity_type="rule_set",
                            entity_id=str(rs.id),
                            partner_id=pid,
                            status=ApprovalStatusEnum.PENDING,
                            maker_user_id=admin.id,
                            maker_email=admin.email,
                            maker_comment="Awaiting maker-checker sign-off for Q1 strict postal campaign.",
                        )
                    )
        db.commit()

        # 4. Add 250 more CRM customers & 250 more Acxiom records
        products = ["TERM_LIFE", "AUTO_INSURANCE", "HOME_INSURANCE", "WHOLE_LIFE"]
        crm_extra = []
        for i in range(250):
            _, _, _, z5, _ = CASS_ANCHOR_ROWS[i % len(CASS_ANCHOR_ROWS)]
            bcode = BANK_SPECS[i % len(BANK_SPECS)][0]
            prod = products[i % len(products)]
            crm_extra.append(
                CrmCustomerFeed(
                    list_type=SuppressionListTypeEnum.EXISTING_CUSTOMER if i < 150 else SuppressionListTypeEnum.PRIOR_RESPONDER,
                    product_code=prod,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1="789 PINE RD",
                    zip5=z5,
                    reason_detail=f"{bcode} {prod} CRM #{30000 + i}",
                )
            )
        db.add_all(crm_extra)

        acx_extra = []
        for i in range(250):
            _, _, _, z5, _ = CASS_ANCHOR_ROWS[(i + 3) % len(CASS_ANCHOR_ROWS)]
            ltype = SuppressionListTypeEnum.DO_NOT_MAIL if i < 150 else SuppressionListTypeEnum.DECEASED
            acx_extra.append(
                AcxiomSuppressionFeed(
                    list_type=ltype,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1="123 N MAIN ST APT 4B",
                    zip5=z5,
                    reason_detail="Acxiom DMA Opt-Out" if ltype == SuppressionListTypeEnum.DO_NOT_MAIL else "Acxiom SSA Death Master",
                )
            )
        acx.add_all(acx_extra)
        acx.commit()

        # Ensure extra state exclusions exist
        for prod, st, reason in [
            ("TERM_LIFE", "NY", "Product not filed with NY DFS"),
            ("AUTO_INSURANCE", "MA", "Massachusetts auto underwriting restriction"),
            ("HOME_INSURANCE", "FL", "Florida coastal windstorm moratorium"),
        ]:
            if db.query(StateProductExclusion).filter_by(product_code=prod, excluded_state=st, is_active=True).count() == 0:
                db.add(StateProductExclusion(product_code=prod, excluded_state=st, reason=reason, is_active=True, created_by_user_id=admin.id))
        db.commit()

        # 5. Ensure Managed Campaigns exist for all 10 banks & run a real pipeline Job for each bank!
        campaigns_by_code: dict[str, Campaign] = {}
        for idx, (code, name, _, _, _) in enumerate(BANK_SPECS):
            ccode = f"{code}_Q1_2027"
            prod = products[idx % len(products)]
            camp = db.query(Campaign).filter_by(campaign_code=ccode).first()
            if camp is None:
                camp = Campaign(
                    campaign_code=ccode,
                    name=f"{name} {prod.replace('_', ' ').title()} Wave",
                    partner_id=partners_by_code[code].id,
                    product_code=prod,
                    start_date=date.today(),
                    end_date=date.today() + timedelta(days=90),
                    target_mail_volume=5000,
                    allowed_states=["TX", "CA", "IL", "NC", "WA", "CO", "GA", "OH", "IN", "MN", "TN", "VA", "OR", "MD"],
                    status=CampaignStatusEnum.ACTIVE,
                    created_by_user_id=admin.id,
                )
                db.add(camp)
                db.flush()
            campaigns_by_code[code] = camp
        db.commit()

        # Use permissive global rule_set for clean bank demo runs so they complete end-to-end
        demo_rs = db.query(RuleSet).filter_by(name="Strict Household + 48m NCOA (Global v2)").first()
        jobs_created = 0
        for idx, (code, _, _, _, _) in enumerate(BANK_SPECS):
            camp = campaigns_by_code[code]
            fname = f"{code.lower()}_q1_wave_demo.csv"
            if db.query(Run).filter_by(partner_id=partners_by_code[code].id, file_name=fname).first() is not None:
                continue
            is_dirty = code in {"TDBANK", "ALLY"}
            raw_bytes = _build_bank_csv(fake, code, dirty=is_dirty)
            run = create_run_from_bytes(
                db,
                partner_id=partners_by_code[code].id,
                campaign_code=camp.campaign_code,
                product_code=camp.product_code,
                file_name=fname,
                file_format="csv",
                received_date=date.today(),
                raw_bytes=raw_bytes,
                actor=admin,
                storage=store,
                rule_set_id=None if is_dirty else (demo_rs.id if demo_rs else None),
            )
            run.campaign_id = camp.id
            db.commit()
            execute_pipeline_for_run(db, run=run, actor=admin, storage=store)
            jobs_created += 1

        print(
            f"DEMO_SEED_OK: partners={db.query(Partner).count()}, users={db.query(User).count()}, "
            f"rulesets={db.query(RuleSet).count()}, campaigns={db.query(Campaign).count()}, "
            f"runs={db.query(Run).count()} (+{jobs_created} new), "
            f"crm={db.query(CrmCustomerFeed).count()}, acxiom={acx.query(AcxiomSuppressionFeed).count()}"
        )
        print("USER_MATRIX:")
        for u in db.query(User).order_by(User.id).all():
            p_codes = [
                p.code for p in db.query(Partner).filter(Partner.id.in_(u.partner_ids or [])).all()
            ] if u.partner_ids else ["ALL (Global)"]
            print(f"  - id={u.id} | {u.email} | role={u.role.value} | active={u.is_active} | banks={p_codes}")
    finally:
        db.close()
        acx.close()


if __name__ == "__main__":
    main()
