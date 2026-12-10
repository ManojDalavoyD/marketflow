"""Append 500+ bank customers to LBG CRM RDS and 500+ compliance records to Acxiom Vendor RDS."""

import sys
from pathlib import Path

from faker import Faker
from sqlalchemy import func

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.acxiom_session import AcxiomSessionLocal  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.suppression import (  # noqa: E402
    AcxiomSuppressionFeed,
    CrmCustomerFeed,
    SuppressionEntry,
    SuppressionList,
    SuppressionListTypeEnum,
    SuppressionStatusEnum,
)
from app.models.user import RoleEnum, User  # noqa: E402

US_ANCHORS = [
    ("NEW YORK", "NY", "10001"),
    ("CHICAGO", "IL", "60601"),
    ("LOS ANGELES", "CA", "90001"),
    ("HOUSTON", "TX", "77001"),
    ("PHOENIX", "AZ", "85001"),
    ("PHILADELPHIA", "PA", "19102"),
    ("SAN ANTONIO", "TX", "78205"),
    ("SAN DIEGO", "CA", "92101"),
    ("DALLAS", "TX", "75201"),
    ("AUSTIN", "TX", "78701"),
    ("CHARLOTTE", "NC", "28202"),
    ("COLUMBUS", "OH", "43215"),
    ("INDIANAPOLIS", "IN", "46204"),
    ("SEATTLE", "WA", "98101"),
    ("DENVER", "CO", "80202"),
    ("BOSTON", "MA", "02108"),
    ("NASHVILLE", "TN", "37201"),
    ("ATLANTA", "GA", "30303"),
    ("MIAMI", "FL", "33131"),
    ("MINNEAPOLIS", "MN", "55401"),
]

STREETS = [
    "100 N MICHIGAN AVE",
    "250 PARK AVE",
    "400 S TRYON ST",
    "555 CALIFORNIA ST",
    "700 LOUISIANA ST",
    "1200 PEACHTREE ST NE",
    "1600 MARKET ST",
    "300 S GRAND AVE",
    "800 MAIN ST",
    "1500 K ST NW",
    "2100 ROSS AVE",
    "450 LEXINGTON AVE",
    "780 MISSION ST",
    "901 MARQUETTE AVE",
    "600 CONGRESS AVE",
]

PRODUCTS = ["TERM_LIFE", "AUTO_INSURANCE", "HOME_INSURANCE", "WHOLE_LIFE"]
BANKS = ["JPMORGAN", "BOFA", "WELLSFARGO", "CITIBANK", "USBANK"]


def main() -> None:
    fake = Faker("en_US")
    Faker.seed(20261210)

    db = SessionLocal()
    acx = AcxiomSessionLocal()
    try:
        crm_before = db.query(func.count(CrmCustomerFeed.id)).scalar() or 0
        acx_before = acx.query(func.count(AcxiomSuppressionFeed.id)).scalar() or 0

        admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
        admin_id = admin.id if admin else 1

        # 1. Append 500 Bank Customers & Prior Responders into Company CRM RDS
        crm_rows: list[CrmCustomerFeed] = []
        for i in range(500):
            _, _, z5 = US_ANCHORS[i % len(US_ANCHORS)]
            street = STREETS[(i * 3) % len(STREETS)]
            bank = BANKS[i % len(BANKS)]
            prod = PRODUCTS[i % len(PRODUCTS)]
            ltype = (
                SuppressionListTypeEnum.EXISTING_CUSTOMER
                if i < 300
                else SuppressionListTypeEnum.PRIOR_RESPONDER
            )
            crm_rows.append(
                CrmCustomerFeed(
                    list_type=ltype,
                    product_code=prod,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1=street,
                    zip5=z5,
                    reason_detail=f"{bank} {prod} Customer #{20000 + i}",
                )
            )
        db.add_all(crm_rows)
        db.flush()

        # Sync into active CRM SuppressionLists so pipeline runs catch them automatically
        for ltype, name, prod_code, subset in [
            (
                SuppressionListTypeEnum.EXISTING_CUSTOMER,
                "LBG Bank Customers Batch (TERM_LIFE)",
                "TERM_LIFE",
                [r for r in crm_rows if r.list_type == SuppressionListTypeEnum.EXISTING_CUSTOMER and r.product_code == "TERM_LIFE"],
            ),
            (
                SuppressionListTypeEnum.PRIOR_RESPONDER,
                "LBG Bank Prior Responders Batch (TERM_LIFE)",
                "TERM_LIFE",
                [r for r in crm_rows if r.list_type == SuppressionListTypeEnum.PRIOR_RESPONDER and r.product_code == "TERM_LIFE"],
            ),
        ]:
            max_ver = db.query(func.max(SuppressionList.version)).filter(SuppressionList.list_type == ltype).scalar() or 0
            sl = SuppressionList(
                list_type=ltype,
                version=max_ver + 1,
                name=name,
                product_code=prod_code,
                source_system="LBG_CRM",
                status=SuppressionStatusEnum.ACTIVE,
                record_count=len(subset),
                uploaded_by_user_id=admin_id,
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
                    for r in subset
                ]
            )

        # 2. Append 500 Do-Not-Mail & Deceased records into Acxiom Vendor RDS
        acx_rows: list[AcxiomSuppressionFeed] = []
        for i in range(500):
            _, _, z5 = US_ANCHORS[(i + 7) % len(US_ANCHORS)]
            street = STREETS[(i * 5 + 1) % len(STREETS)]
            ltype = (
                SuppressionListTypeEnum.DO_NOT_MAIL
                if i < 300
                else SuppressionListTypeEnum.DECEASED
            )
            acx_rows.append(
                AcxiomSuppressionFeed(
                    list_type=ltype,
                    std_first_name=fake.first_name().upper(),
                    std_last_name=fake.last_name().upper(),
                    std_address_line_1=street,
                    zip5=z5,
                    reason_detail="Acxiom DMA Opt-Out" if ltype == SuppressionListTypeEnum.DO_NOT_MAIL else "Acxiom SSA Death Master File",
                )
            )
        acx.add_all(acx_rows)
        acx.commit()

        # Sync Acxiom batch into active Company SuppressionLists
        for ltype, name, subset in [
            (
                SuppressionListTypeEnum.DO_NOT_MAIL,
                "Acxiom DMA Opt-Out Batch v2",
                [r for r in acx_rows if r.list_type == SuppressionListTypeEnum.DO_NOT_MAIL],
            ),
            (
                SuppressionListTypeEnum.DECEASED,
                "Acxiom SSA Death Master Batch v2",
                [r for r in acx_rows if r.list_type == SuppressionListTypeEnum.DECEASED],
            ),
        ]:
            max_ver = db.query(func.max(SuppressionList.version)).filter(SuppressionList.list_type == ltype).scalar() or 0
            sl = SuppressionList(
                list_type=ltype,
                version=max_ver + 1,
                name=name,
                product_code=None,
                source_system="ACXIOM_VENDOR",
                status=SuppressionStatusEnum.ACTIVE,
                record_count=len(subset),
                uploaded_by_user_id=admin_id,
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
                    for r in subset
                ]
            )

        db.commit()
        crm_after = db.query(func.count(CrmCustomerFeed.id)).scalar() or 0
        acx_after = acx.query(func.count(AcxiomSuppressionFeed.id)).scalar() or 0
        print(f"SEED_OK: crm_customer_feed {crm_before} -> {crm_after}, acxiom_suppression_feed {acx_before} -> {acx_after}")
    finally:
        db.close()
        acx.close()


if __name__ == "__main__":
    main()
