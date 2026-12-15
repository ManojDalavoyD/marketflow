"""Bombard RDS (Company + Acxiom) with 500+ USPS Pub 28 CASS, 300 NCOALink, 500 CRM, and 200 Acxiom rows."""

from datetime import date, timedelta
from pathlib import Path
import random
import sys

from faker import Faker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import AcxiomSessionLocal, SessionLocal  # noqa: E402
from app.models.reference import (  # noqa: E402
    AddressReference,
    MoversReference,
    ReferenceDataset,
    ReferenceDatasetStatusEnum,
    ReferenceDatasetTypeEnum,
)
from app.models.suppression import (  # noqa: E402
    AcxiomSuppressionFeed,
    CrmCustomerFeed,
    SuppressionListTypeEnum,
)
from app.models.user import User  # noqa: E402

US_METROS: list[tuple[str, str, str]] = [
    ("AUSTIN", "TX", "78701"),
    ("DALLAS", "TX", "75201"),
    ("HOUSTON", "TX", "77002"),
    ("NEW YORK", "NY", "10001"),
    ("CHICAGO", "IL", "60601"),
    ("LOS ANGELES", "CA", "90012"),
    ("SAN FRANCISCO", "CA", "94105"),
    ("MIAMI", "FL", "33131"),
    ("SEATTLE", "WA", "98101"),
    ("BOSTON", "MA", "02108"),
    ("ATLANTA", "GA", "30303"),
    ("DENVER", "CO", "80202"),
    ("PHOENIX", "AZ", "85004"),
    ("CHARLOTTE", "NC", "28202"),
    ("MINNEAPOLIS", "MN", "55401"),
]

STREET_NAMES = [
    "MAIN ST", "OAK AVE", "PINE RD", "MAPLE DR", "CEDAR LN", "ELM ST", "WASHINGTON BLVD",
    "PARK AVE", "BROADWAY", "MARKET ST", "CONGRESS AVE", "PEACHTREE ST", "LAKE SHORE DR",
    "SUNSET BLVD", "CHESTNUT ST", "WALNUT ST", "LINCOLN AVE", "MADISON AVE", "FRANKLIN ST",
    "JEFFERSON BLVD", "HARBOR DR", "RIVER RD", "HILLCREST AVE", "MEADOW LN", "SPRING ST",
]

PRODUCTS = ["TERM_LIFE", "AUTO_LOAN", "HOME_INS", "MEDICARE", "UMBRELLA"]


def seed_bulk_us_data(
    cass_count: int = 500,
    ncoa_count: int = 300,
    crm_count: int = 500,
    acxiom_count: int = 200,
) -> dict[str, int]:
    """Insert bulk US-standard reference, CRM, and Acxiom rows idempotently."""
    fake = Faker("en_US")
    Faker.seed(20261215)
    rng = random.Random(20261215)

    db = SessionLocal()
    acx = AcxiomSessionLocal()
    try:
        admin = db.query(User).first()
        admin_id = admin.id if admin else 1

        cass_ds = (
            db.query(ReferenceDataset)
            .filter(ReferenceDataset.dataset_type == ReferenceDatasetTypeEnum.ADDRESS_CASS)
            .order_by(ReferenceDataset.id.desc())
            .first()
        )
        if cass_ds is None:
            cass_ds = ReferenceDataset(
                name="USPS_CASS_BULK_2026",
                dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
                version=1,
                status=ReferenceDatasetStatusEnum.ACTIVE,
                record_count=0,
                uploaded_by_user_id=admin_id,
            )
            db.add(cass_ds)
            db.flush()

        ncoa_ds = (
            db.query(ReferenceDataset)
            .filter(ReferenceDataset.dataset_type == ReferenceDatasetTypeEnum.MOVERS_NCOA)
            .order_by(ReferenceDataset.id.desc())
            .first()
        )
        if ncoa_ds is None:
            ncoa_ds = ReferenceDataset(
                name="USPS_NCOA_BULK_2026",
                dataset_type=ReferenceDatasetTypeEnum.MOVERS_NCOA,
                version=1,
                status=ReferenceDatasetStatusEnum.ACTIVE,
                record_count=0,
                uploaded_by_user_id=admin_id,
            )
            db.add(ncoa_ds)
            db.flush()

        existing_cass = {
            (r.std_address_line_1, r.zip5)
            for r in db.query(AddressReference.std_address_line_1, AddressReference.zip5).all()
        }
        added_cass = 0
        cass_pool: list[tuple[str, str, str, str]] = []
        for idx in range(cass_count):
            city, state, zip5 = US_METROS[idx % len(US_METROS)]
            num = 100 + (idx * 7) % 9800
            street = STREET_NAMES[idx % len(STREET_NAMES)]
            addr = f"{num} {street}"
            zip4 = f"{1000 + (idx * 13) % 8999:04d}"
            is_multi = (idx % 5 == 0)
            cass_pool.append((addr, city, state, zip5))
            if (addr, zip5) not in existing_cass:
                existing_cass.add((addr, zip5))
                db.add(
                    AddressReference(
                        dataset_id=cass_ds.id,
                        std_address_line_1=addr,
                        std_city=city,
                        std_state=state,
                        zip5=zip5,
                        zip4=zip4,
                        is_multi_unit=is_multi,
                        valid_units=["101", "102", "201", "202"] if is_multi else [],
                    )
                )
                added_cass += 1
        cass_ds.record_count = (cass_ds.record_count or 0) + added_cass

        added_ncoa = 0
        today = date.today()
        for idx in range(ncoa_count):
            fn = fake.first_name().upper()
            ln = fake.last_name().upper()
            old_addr, _, _, old_zip = cass_pool[idx % len(cass_pool)]
            new_city, new_state, new_zip = US_METROS[(idx + 3) % len(US_METROS)]
            new_addr = f"{200 + (idx * 11) % 8900} {STREET_NAMES[(idx + 5) % len(STREET_NAMES)]}"
            move_dt = today - timedelta(days=rng.randint(30, 1200))
            db.add(
                MoversReference(
                    dataset_id=ncoa_ds.id,
                    std_first_name=fn,
                    std_last_name=ln,
                    old_std_address=old_addr,
                    old_zip5=old_zip,
                    new_address_line_1=new_addr,
                    new_city=new_city,
                    new_state=new_state,
                    new_zip5=new_zip,
                    new_zip4=f"{2000 + (idx * 17) % 7999:04d}",
                    move_date=move_dt,
                )
            )
            added_ncoa += 1
        ncoa_ds.record_count = (ncoa_ds.record_count or 0) + added_ncoa

        added_crm = 0
        for idx in range(crm_count):
            fn = fake.first_name().upper()
            ln = fake.last_name().upper()
            addr, _, _, zip5 = cass_pool[idx % len(cass_pool)]
            ltype = SuppressionListTypeEnum.EXISTING_CUSTOMER if idx % 4 != 0 else SuppressionListTypeEnum.PRIOR_RESPONDER
            db.add(
                CrmCustomerFeed(
                    list_type=ltype,
                    product_code=PRODUCTS[idx % len(PRODUCTS)],
                    std_first_name=fn,
                    std_last_name=ln,
                    std_address_line_1=addr,
                    zip5=zip5,
                    reason_detail=f"Bulk seeded {ltype.value}",
                )
            )
            added_crm += 1

        added_acxiom = 0
        for idx in range(acxiom_count):
            fn = fake.first_name().upper()
            ln = fake.last_name().upper()
            addr, _, _, zip5 = cass_pool[(idx + 17) % len(cass_pool)]
            ltype = SuppressionListTypeEnum.DO_NOT_MAIL if idx % 3 != 0 else SuppressionListTypeEnum.DECEASED
            acx.add(
                AcxiomSuppressionFeed(
                    list_type=ltype,
                    std_first_name=fn,
                    std_last_name=ln,
                    std_address_line_1=addr,
                    zip5=zip5,
                )
            )
            added_acxiom += 1

        db.commit()
        acx.commit()
        return {
            "added_cass": added_cass,
            "added_ncoa": added_ncoa,
            "added_crm": added_crm,
            "added_acxiom": added_acxiom,
        }
    finally:
        db.close()
        acx.close()


if __name__ == "__main__":
    summary = seed_bulk_us_data()
    print("Bulk US RDS seeding complete:", summary)
