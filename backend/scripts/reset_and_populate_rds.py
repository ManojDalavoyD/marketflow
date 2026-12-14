"""Reset transactional/reference/suppression tables and populate rich, realistic US datasets
across both Company/LBG RDS (`DATABASE_URL`) and Acxiom Vendor RDS (`ACXIOM_DATABASE_URL`).
"""

from datetime import date, timedelta

from faker import Faker

from app.core.security import hash_password
from app.db.init_db import init_db
from app.db.session import AcxiomSessionLocal, SessionLocal, acxiom_engine, engine
from app.models.approval import ApprovalRequest
from app.models.campaign import Campaign, CampaignMailedPool, CampaignStatusEnum
from app.models.dbm import DbmJobReport
from app.models.ingestion import IngestedFile
from app.models.partner import Partner, PartnerLayout
from app.models.reference import (
    AddressReference,
    MoversReference,
    ReferenceDataset,
    ReferenceDatasetStatusEnum,
    ReferenceDatasetTypeEnum,
)
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule
from app.models.run import RecordLineage, Run, RunStepMetric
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
from app.services.rules_service import DEFAULT_RULE_CONFIG
from app.services.run_service import create_run_from_bytes, execute_pipeline_for_run

# Real US city / state / ZIP5 anchors across all 50 states + DC
US_CITY_ANCHORS: list[tuple[str, str, str, str]] = [
    ("BIRMINGHAM", "AL", "35203", "2001"),
    ("ANCHORAGE", "AK", "99501", "1102"),
    ("PHOENIX", "AZ", "85004", "2203"),
    ("LITTLE ROCK", "AR", "72201", "3304"),
    ("LOS ANGELES", "CA", "90028", "5501"),
    ("SAN FRANCISCO", "CA", "94105", "4102"),
    ("DENVER", "CO", "80202", "1905"),
    ("HARTFORD", "CT", "06103", "2106"),
    ("WILMINGTON", "DE", "19801", "3007"),
    ("WASHINGTON", "DC", "20500", "0003"),
    ("MIAMI", "FL", "33131", "3310"),
    ("ORLANDO", "FL", "32801", "1408"),
    ("ATLANTA", "GA", "30303", "1802"),
    ("HONOLULU", "HI", "96813", "2509"),
    ("BOISE", "ID", "83702", "3610"),
    ("SPRINGFIELD", "IL", "62701", "1001"),
    ("CHICAGO", "IL", "60601", "2204"),
    ("CHICAGO", "IL", "60611", "4412"),
    ("INDIANAPOLIS", "IN", "46204", "1711"),
    ("DES MOINES", "IA", "50309", "2812"),
    ("WICHITA", "KS", "67202", "3913"),
    ("LOUISVILLE", "KY", "40202", "4114"),
    ("NEW ORLEANS", "LA", "70112", "5215"),
    ("PORTLAND", "ME", "04101", "6316"),
    ("BALTIMORE", "MD", "21201", "7417"),
    ("BOSTON", "MA", "02108", "8518"),
    ("DETROIT", "MI", "48226", "3402"),
    ("MINNEAPOLIS", "MN", "55401", "9619"),
    ("JACKSON", "MS", "39201", "1020"),
    ("ST LOUIS", "MO", "63101", "2121"),
    ("BILLINGS", "MT", "59101", "3222"),
    ("OMAHA", "NE", "68102", "4323"),
    ("LAS VEGAS", "NV", "89101", "5424"),
    ("MANCHESTER", "NH", "03101", "6525"),
    ("NEWARK", "NJ", "07102", "7626"),
    ("ALBUQUERQUE", "NM", "87102", "8727"),
    ("NEW YORK", "NY", "10012", "3301"),
    ("BUFFALO", "NY", "14202", "9828"),
    ("CHARLOTTE", "NC", "28202", "1929"),
    ("FARGO", "ND", "58102", "2030"),
    ("CLEVELAND", "OH", "44113", "2201"),
    ("COLUMBUS", "OH", "43215", "3131"),
    ("OKLAHOMA CITY", "OK", "73102", "4232"),
    ("PORTLAND", "OR", "97204", "5333"),
    ("PHILADELPHIA", "PA", "19102", "2100"),
    ("PROVIDENCE", "RI", "02903", "6434"),
    ("COLUMBIA", "SC", "29201", "7535"),
    ("SIOUX FALLS", "SD", "57104", "8636"),
    ("NASHVILLE", "TN", "37219", "9737"),
    ("AUSTIN", "TX", "78701", "3228"),
    ("DALLAS", "TX", "75201", "1838"),
    ("SALT LAKE CITY", "UT", "84111", "2939"),
    ("BURLINGTON", "VT", "05401", "3040"),
    ("RICHMOND", "VA", "23219", "4141"),
    ("SEATTLE", "WA", "98101", "1604"),
    ("CHARLESTON", "WV", "25301", "5242"),
    ("MILWAUKEE", "WI", "53202", "6343"),
    ("CHEYENNE", "WY", "82001", "7444"),
]

USPS_STREETS = [
    ("123 N MAIN ST APT 4B", True, ["APT 4B", "APT 4A"]),
    ("789 PINE RD", False, []),
    ("1450 LAKE SHORE DR APT 12C", True, ["APT 12C", "APT 12D"]),
    ("500 BROADWAY", False, []),
    ("4200 SUNSET BLVD STE 300", True, ["STE 300", "STE 310"]),
    ("1600 PENNSYLVANIA AVE NW", False, []),
    ("200 PEACHTREE ST NW", False, []),
    ("600 CONGRESS AVE", False, []),
    ("1100 BRICKELL AVE STE 500", True, ["STE 500", "STE 501"]),
    ("400 PINE ST", False, []),
    ("1500 MARKET ST", False, []),
    ("100 PUBLIC SQ", False, []),
    ("200 WOODWARD AVE", False, []),
    ("99 ELM ST", False, []),
    ("850 W WASHINGTON ST", False, []),
    ("310 S MICHIGAN AVE APT 8A", True, ["APT 8A", "APT 8B"]),
    ("2400 E CAMELBACK RD STE 200", True, ["STE 200"]),
    ("742 EVERGREEN TER", False, []),
    ("1010 OAKLAND PKWY", False, []),
    ("555 CAPITOL MALL", False, []),
]


def reset_and_populate() -> None:
    init_db()
    fake = Faker("en_US")
    Faker.seed(2026)

    db = SessionLocal()
    acxiom_db = AcxiomSessionLocal() if acxiom_engine is not engine else db

    try:
        # 1. Clear old transactional, campaign, partner, reference, suppression & feed rows (preserve users)
        for model in (
            CampaignMailedPool,
            RecordLineage,
            RunStepMetric,
            DbmJobReport,
            ApprovalRequest,
            IngestedFile,
            Run,
            Campaign,
            PartnerLayout,
            Partner,
            SuppressionEntry,
            SuppressionList,
            StateProductExclusion,
            CrmCustomerFeed,
        ):
            db.query(model).delete()
        db.commit()

        for ref_model in (AddressReference, MoversReference, ReferenceDataset, AcxiomSuppressionFeed):
            acxiom_db.query(ref_model).delete()
        acxiom_db.commit()

        # 2. Ensure core RBAC users exist
        if db.query(User).count() == 0:
            for email, name, role, pids in [
                ("admin@lbg.com", "Priya Admin", RoleEnum.ADMIN, []),
                ("ops@lbg.com", "Alex DataOps", RoleEnum.DATA_OPS, []),
                ("analyst@lbg.com", "Priya Analyst", RoleEnum.ANALYST, [1]),
                ("readonly@lbg.com", "Audit Viewer", RoleEnum.READ_ONLY, [1]),
            ]:
                db.add(
                    User(
                        email=email,
                        full_name=name,
                        hashed_password=hash_password("StrongPass123!"),
                        role=role,
                        partner_ids=pids,
                    )
                )
            db.commit()

        admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
        assert admin is not None

        # 3. Seed 5 famous US Partner Banks & active layouts (SES-verified email for demo)
        partner_specs = [
            ("JPMORGAN", "JPMorgan Chase & Co.", "dalavoymanoj610@gmail.com", "partners/jpmorgan/inbox/", "0 6 * * 1"),
            ("BOFA", "Bank of America", "dalavoymanoj610@gmail.com", "partners/bofa/inbox/", "0 7 * * 2"),
            ("WELLSFARGO", "Wells Fargo & Company", "dalavoymanoj610@gmail.com", "partners/wellsfargo/inbox/", "0 8 * * 3"),
            ("CITIBANK", "Citibank N.A.", "dalavoymanoj610@gmail.com", "partners/citibank/inbox/", "0 9 * * 4"),
            ("USBANK", "U.S. Bank National Association", "dalavoymanoj610@gmail.com", "partners/usbank/inbox/", "0 10 * * 5"),
        ]
        seeded_partners: dict[str, Partner] = {}
        for code, pname, email, prefix, cron in partner_specs:
            p = Partner(
                code=code,
                name=pname,
                contact_email=email,
                s3_landing_prefix=prefix,
                delivery_schedule_cron=cron,
            )
            db.add(p)
            db.flush()
            seeded_partners[code] = p
            db.add(
                PartnerLayout(
                    partner_id=p.id,
                    version=1,
                    name=f"{pname} Standard CSV",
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
        # Re-scope Analyst & Read-only demo users to JPMorgan Chase (first bank)
        jpm_id = seeded_partners["JPMORGAN"].id
        for u in db.query(User).filter(User.role.in_([RoleEnum.ANALYST, RoleEnum.READ_ONLY])).all():
            u.partner_ids = [jpm_id]
        db.commit()

        # Ensure baseline active RuleSet exists
        if db.query(RuleSet).filter_by(status=RuleSetStatusEnum.ACTIVE).count() == 0:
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

        # 4. Populate Acxiom Vendor RDS: CASS AddressReference (160+ rows across all 50 states + DC)
        cass_rows: list[tuple[str, str, str, str, str, bool, list[str]]] = []
        seen_keys: set[tuple[str, str, str, str]] = set()
        for city, state, zip5, zip4 in US_CITY_ANCHORS:
            # Anchor primary streets in each city/state
            for street, multi, units in USPS_STREETS[:3]:
                key = (street, city, state, zip5)
                if key not in seen_keys:
                    seen_keys.add(key)
                    cass_rows.append((street, city, state, zip5, zip4, multi, units))
        # Ensure all 20 USPS_STREETS exist in IL/NY/CA/TX/FL/DC/MI/OH/WA/PA/GA
        for idx, (street, multi, units) in enumerate(USPS_STREETS):
            city, state, zip5, zip4 = US_CITY_ANCHORS[idx % len(US_CITY_ANCHORS)]
            key = (street, city, state, zip5)
            if key not in seen_keys:
                seen_keys.add(key)
                cass_rows.append((street, city, state, zip5, zip4, multi, units))

        cass_ds = ReferenceDataset(
            dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
            version=1,
            name="USPS CASS National 50-State Reference v1",
            record_count=len(cass_rows),
            status=ReferenceDatasetStatusEnum.ACTIVE,
            uploaded_by_user_id=admin.id,
        )
        acxiom_db.add(cass_ds)
        acxiom_db.flush()
        acxiom_db.add_all(
            [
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
                for addr, city, state, zip5, zip4, multi, units in cass_rows
            ]
        )

        # 5. Populate Acxiom Vendor RDS: NCOALink MoversReference (35 movers)
        ncoa_rows = [
            ("MARY", "JONES", "789 PINE RD", "60601", "1450 LAKE SHORE DR APT 12C", "CHICAGO", "IL", "60611", "4412", date.today() - timedelta(days=120)),
            ("ROBERT", "MILLER", "100 PUBLIC SQ", "44113", "200 WOODWARD AVE", "DETROIT", "MI", "48226", "3402", date.today() - timedelta(days=90)),
            ("DAVID", "WILSON", "500 BROADWAY", "10012", "600 CONGRESS AVE", "AUSTIN", "TX", "78701", "3228", date.today() - timedelta(days=200)),
        ]
        for i in range(32):
            old_city, old_st, old_z5, _ = US_CITY_ANCHORS[i % len(US_CITY_ANCHORS)]
            new_city, new_st, new_z5, new_z4 = US_CITY_ANCHORS[(i + 7) % len(US_CITY_ANCHORS)]
            ncoa_rows.append(
                (
                    fake.first_name().upper(),
                    fake.last_name().upper(),
                    USPS_STREETS[i % len(USPS_STREETS)][0],
                    old_z5,
                    USPS_STREETS[(i + 5) % len(USPS_STREETS)][0],
                    new_city,
                    new_st,
                    new_z5,
                    new_z4,
                    date.today() - timedelta(days=30 + i * 25),
                )
            )
        ncoa_ds = ReferenceDataset(
            dataset_type=ReferenceDatasetTypeEnum.MOVERS_NCOA,
            version=1,
            name="USPS NCOALink 48-Month Movers v1",
            record_count=len(ncoa_rows),
            status=ReferenceDatasetStatusEnum.ACTIVE,
            uploaded_by_user_id=admin.id,
        )
        acxiom_db.add(ncoa_ds)
        acxiom_db.flush()
        acxiom_db.add_all(
            [
                MoversReference(
                    dataset_id=ncoa_ds.id,
                    std_first_name=fn,
                    std_last_name=ln,
                    old_std_address=old_addr,
                    old_zip5=old_z5,
                    new_address_line_1=new_addr,
                    new_city=new_city,
                    new_state=new_st,
                    new_zip5=new_z5,
                    new_zip4=new_z4,
                    move_date=mdate,
                )
                for fn, ln, old_addr, old_z5, new_addr, new_city, new_st, new_z5, new_z4, mdate in ncoa_rows
            ]
        )

        # 6. Populate Acxiom Vendor RDS: AcxiomSuppressionFeed (50 DNM + 50 Deceased = 100)
        acxiom_feeds = [
            AcxiomSuppressionFeed(
                list_type=SuppressionListTypeEnum.DO_NOT_MAIL,
                std_first_name="JANE",
                std_last_name="DOE",
                std_address_line_1="99 ELM ST",
                zip5="60601",
                reason_detail="Acxiom DMA Opt-Out Registry",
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
        for i in range(49):
            _, _, z5, _ = US_CITY_ANCHORS[i % len(US_CITY_ANCHORS)]
            acxiom_feeds.append(
                AcxiomSuppressionFeed(
                    list_type=SuppressionListTypeEnum.DO_NOT_MAIL,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1=USPS_STREETS[i % len(USPS_STREETS)][0],
                    zip5=z5,
                    reason_detail="Acxiom DMA Opt-Out Registry",
                )
            )
            acxiom_feeds.append(
                AcxiomSuppressionFeed(
                    list_type=SuppressionListTypeEnum.DECEASED,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1=USPS_STREETS[(i + 3) % len(USPS_STREETS)][0],
                    zip5=z5,
                    reason_detail="Acxiom SSA Death Master File",
                )
            )
        acxiom_db.add_all(acxiom_feeds)
        acxiom_db.commit()

        # 7. Populate Company RDS: CrmCustomerFeed (50 Existing Customers + 50 Prior Responders = 100)
        products = ["TERM_LIFE", "WHOLE_LIFE", "AUTO_INSURANCE", "HOME_INSURANCE"]
        crm_feeds = [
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
                reason_detail="LBG CRM Quote Response (45 days)",
            ),
        ]
        for i in range(98):
            _, _, z5, _ = US_CITY_ANCHORS[(i + 5) % len(US_CITY_ANCHORS)]
            ltype = (
                SuppressionListTypeEnum.EXISTING_CUSTOMER
                if i < 49
                else SuppressionListTypeEnum.PRIOR_RESPONDER
            )
            prod = products[i % len(products)]
            crm_feeds.append(
                CrmCustomerFeed(
                    list_type=ltype,
                    product_code=prod,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1=USPS_STREETS[i % len(USPS_STREETS)][0],
                    zip5=z5,
                    reason_detail=f"LBG CRM {prod} #{10000 + i}",
                )
            )
        db.add_all(crm_feeds)
        db.flush()

        # 8. Populate Company RDS: Active Baseline SuppressionLists synced from Acxiom & CRM
        for ltype, name, prod, src, rows in [
            (
                SuppressionListTypeEnum.DO_NOT_MAIL,
                "Acxiom DMA Opt-Out Registry v1",
                None,
                "ACXIOM_VENDOR",
                [r for r in acxiom_feeds if r.list_type == SuppressionListTypeEnum.DO_NOT_MAIL],
            ),
            (
                SuppressionListTypeEnum.DECEASED,
                "Acxiom SSA Death Master File v1",
                None,
                "ACXIOM_VENDOR",
                [r for r in acxiom_feeds if r.list_type == SuppressionListTypeEnum.DECEASED],
            ),
            (
                SuppressionListTypeEnum.EXISTING_CUSTOMER,
                "LBG CRM Active TERM_LIFE Holders v1",
                "TERM_LIFE",
                "LBG_CRM",
                [
                    r
                    for r in crm_feeds
                    if r.list_type == SuppressionListTypeEnum.EXISTING_CUSTOMER
                    and r.product_code == "TERM_LIFE"
                ],
            ),
            (
                SuppressionListTypeEnum.PRIOR_RESPONDER,
                "LBG CRM 90-Day Prior Responders (TERM_LIFE) v1",
                "TERM_LIFE",
                "LBG_CRM",
                [
                    r
                    for r in crm_feeds
                    if r.list_type == SuppressionListTypeEnum.PRIOR_RESPONDER
                    and r.product_code == "TERM_LIFE"
                ],
            ),
        ]:
            sl = SuppressionList(
                list_type=ltype,
                version=1,
                name=name,
                product_code=prod,
                source_system=src,
                status=SuppressionStatusEnum.ACTIVE,
                record_count=len(rows),
                uploaded_by_user_id=admin.id,
            )
            db.add(sl)
            db.flush()
            db.add_all(
                [
                    SuppressionEntry(
                        list_id=sl.id,
                        match_key=f"{r.std_first_name}|{r.std_last_name}|{r.std_address_line_1}|{r.zip5}",
                        std_first_name=r.std_first_name,
                        std_last_name=r.std_last_name,
                        std_address_line_1=r.std_address_line_1,
                        zip5=r.zip5,
                        reason_detail=r.reason_detail,
                    )
                    for r in rows
                ]
            )

        # 9. Populate State/Product Regulatory Exclusions
        exclusions = [
            ("TERM_LIFE_A", "NY", "Product not filed with NY Department of Financial Services"),
            ("TERM_LIFE", "NY", "Product not filed with NY Department of Financial Services"),
            ("AUTO_INSURANCE", "MA", "Massachusetts state auto underwriting restriction"),
            ("AUTO_INSURANCE", "MI", "Michigan no-fault statutory exclusion"),
            ("WHOLE_LIFE", "CA", "California life illustration filing pending"),
            ("HOME_INSURANCE", "FL", "Florida coastal windstorm moratorium"),
            ("HOME_INSURANCE", "LA", "Louisiana coastal underwriting freeze"),
        ]
        for prod, st, reason in exclusions:
            db.add(
                StateProductExclusion(
                    product_code=prod,
                    excluded_state=st,
                    reason=reason,
                    is_active=True,
                    created_by_user_id=admin.id,
                )
            )
        db.commit()

        # 10. Seed 4 Managed Campaigns across the 5 US Banks + 3 realistic Demo Jobs
        campaigns = [
            Campaign(
                campaign_code="CAMP2026_Q4",
                name="Q4 Term Life Acquisition (JPMorgan)",
                partner_id=seeded_partners["JPMORGAN"].id,
                product_code="TERM_LIFE",
                target_mail_volume=50000,
                budget_usd=32500.0,
                cost_per_piece_usd=0.65,
                control_holdout_pct=5.0,
                allowed_states=[],
                status=CampaignStatusEnum.ACTIVE,
                created_by_user_id=admin.id,
            ),
            Campaign(
                campaign_code="BOFA_AUTO_Q1",
                name="Bank of America Auto Cross-Sell",
                partner_id=seeded_partners["BOFA"].id,
                product_code="AUTO_INSURANCE",
                target_mail_volume=25000,
                budget_usd=16250.0,
                cost_per_piece_usd=0.65,
                control_holdout_pct=10.0,
                allowed_states=["IL", "TX", "OH", "PA", "FL", "CA", "WA", "CO"],
                status=CampaignStatusEnum.ACTIVE,
                created_by_user_id=admin.id,
            ),
            Campaign(
                campaign_code="WF_HOME_2027",
                name="Wells Fargo Home Protection",
                partner_id=seeded_partners["WELLSFARGO"].id,
                product_code="HOME_INSURANCE",
                target_mail_volume=30000,
                budget_usd=19500.0,
                cost_per_piece_usd=0.65,
                control_holdout_pct=0.0,
                allowed_states=[],
                status=CampaignStatusEnum.ACTIVE,
                created_by_user_id=admin.id,
            ),
            Campaign(
                campaign_code="CITI_WL_2027",
                name="Citibank Whole Life Elite",
                partner_id=seeded_partners["CITIBANK"].id,
                product_code="WHOLE_LIFE",
                target_mail_volume=20000,
                budget_usd=13000.0,
                cost_per_piece_usd=0.65,
                control_holdout_pct=5.0,
                allowed_states=["IL", "TX", "NY", "VA", "NC", "GA", "AZ"],
                status=CampaignStatusEnum.ACTIVE,
                created_by_user_id=admin.id,
            ),
        ]
        db.add_all(campaigns)
        db.commit()

        # Execute 3 realistic Demo Jobs (Wave 1, Wave 2 pooled, and 1 NEEDS_REVIEW breach)
        demo_jobs = [
            (
                seeded_partners["JPMORGAN"].id,
                "CAMP2026_Q4",
                "TERM_LIFE",
                "jpmorgan_q4_wave1.csv",
                (
                    "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
                    "JP101,Michael,Carter,123 North Main Street Apartment 4B,Springfield,IL,62701,1982-04-15\n"
                    "JP102,Sarah,Jenkins,789 Pine Road,Los Angeles,CA,90028,1986-09-22\n"
                    "JP103,Daniel,Brooks,1450 Lake Shore Drive Apartment 12C,Seattle,WA,98101,1979-11-08\n"
                    "JP104,Emily,Watson,123 N Main St Apt 4B,Richmond,VA,23219,1990-02-14\n"
                    "JP105,Kevin,Turner,789 Pine Rd,Denver,CO,80202,1984-07-30\n"
                ).encode("utf-8"),
            ),
            (
                seeded_partners["JPMORGAN"].id,
                "CAMP2026_Q4",
                "TERM_LIFE",
                "jpmorgan_q4_wave2_hygiene.csv",
                (
                    "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
                    "JP101,Michael,Carter,123 North Main Street Apartment 4B,Springfield,IL,62701,1982-04-15\n"
                    "JP202,Rachel,Adams,1450 Lake Shore Dr Apt 12C,Phoenix,AZ,85004,1975-03-19\n"
                    "JP203,Brian,Foster,123 North Main Street Apartment 4B,Atlanta,GA,30303,1988-12-05\n"
                    "JP204,Laura,Foster,123 N Main St Apt 4B,Atlanta,GA,30303,1989-01-10\n"
                    "JP205,Mary,Jones,789 Pine Road,Chicago,IL,60601,1985-03-15\n"
                ).encode("utf-8"),
            ),
            (
                seeded_partners["BOFA"].id,
                "BOFA_AUTO_Q1",
                "AUTO_INSURANCE",
                "bofa_auto_dirty_review.csv",
                (
                    "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
                    "BA101,Megan,Bennett,123 N Main St Apt 4B,Austin,TX,78701,1985-01-17\n"
                    "BA102,Andrew,Coleman,789 Pine Rd,Columbus,OH,43215,1980-10-03\n"
                    "BA103,Bad,ZipUser,100 Main St,Chicago,IL,ABCDE,1988-04-10\n"
                    "BA104,Young,Lead,789 Pine Rd,Denver,CO,80202,2016-01-01\n"
                ).encode("utf-8"),
            ),
        ]
        for pid, ccode, pcode, fname, raw_b in demo_jobs:
            run_obj = create_run_from_bytes(
                db,
                partner_id=pid,
                campaign_code=ccode,
                product_code=pcode,
                file_name=fname,
                file_format="csv",
                received_date=date.today(),
                raw_bytes=raw_b,
                actor=admin,
            )
            execute_pipeline_for_run(db, run=run_obj, actor=admin)

        print(
            f"POPULATE_OK: Banks=5, Campaigns={len(campaigns)}, Jobs={len(demo_jobs)}, "
            f"CASS={len(cass_rows)}, NCOA={len(ncoa_rows)}, "
            f"Acxiom={len(acxiom_feeds)}, CRM={len(crm_feeds)}, Exclusions={len(exclusions)}"
        )
    finally:
        if acxiom_db is not db:
            acxiom_db.close()
        db.close()


if __name__ == "__main__":
    reset_and_populate()
