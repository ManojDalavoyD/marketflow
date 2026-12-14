"""Seed 150 USPS CASS addresses, 120 NCOALink movers, and 120 Acxiom suppression rows
following USPS Publication 28 & US direct-mail standards, and optionally export
`docs/architecture/US_REFERENCE_DATASETS.md`.
"""

import argparse
from datetime import date, timedelta
from pathlib import Path
import sys

from faker import Faker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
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
    SuppressionListTypeEnum,
)
from app.models.user import RoleEnum, User  # noqa: E402

# All 50 US states + DC with authentic USPS city, state, ZIP5, ZIP+4 anchors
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
    ("CHARLOTTE", "NC", "28202", "1929"),
    ("FARGO", "ND", "58102", "2030"),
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

# USPS Pub 28 standardized street patterns
USPS_STREET_TEMPLATES: list[tuple[str, bool, list[str]]] = [
    ("100 N MICHIGAN AVE STE 400", True, ["STE 400", "STE 410"]),
    ("250 PARK AVE", False, []),
    ("400 S TRYON ST APT 2B", True, ["APT 2B", "APT 2C"]),
    ("555 CALIFORNIA ST", False, []),
    ("600 CONGRESS AVE", False, []),
    ("700 LOUISIANA ST STE 1200", True, ["STE 1200", "STE 1210"]),
    ("800 MAIN ST", False, []),
    ("1200 PEACHTREE ST NE", False, []),
    ("1450 LAKE SHORE DR APT 12C", True, ["APT 12C", "APT 12D"]),
    ("1600 MARKET ST", False, []),
    ("2100 ROSS AVE", False, []),
    ("4200 SUNSET BLVD STE 300", True, ["STE 300", "STE 310"]),
]


def build_datasets() -> tuple[
    list[tuple[str, str, str, str, str, bool, list[str]]],
    list[tuple[str, str, str, str, str, str, str, str, str, date]],
    list[tuple[SuppressionListTypeEnum, str, str, str, str, str]],
]:
    fake = Faker("en_US")
    Faker.seed(20261211)

    # 1. 150 CASS AddressReference rows (USPS Pub 28)
    cass_rows: list[tuple[str, str, str, str, str, bool, list[str]]] = []
    for i in range(150):
        city, state, zip5, zip4 = US_CITY_ANCHORS[i % len(US_CITY_ANCHORS)]
        tmpl, multi, units = USPS_STREET_TEMPLATES[i % len(USPS_STREET_TEMPLATES)]
        house_num = 100 + (i * 17) % 8900
        parts = tmpl.split(" ", 1)
        street = f"{house_num} {parts[1]}"
        cass_rows.append((street, city, state, zip5, zip4, multi, units))

    # 2. 120 NCOALink MoversReference rows (within 18/48-month lookback)
    ncoa_rows: list[tuple[str, str, str, str, str, str, str, str, str, date]] = []
    base_date = date(2026, 12, 1)
    for i in range(120):
        _, _, old_z5, _ = US_CITY_ANCHORS[i % len(US_CITY_ANCHORS)]
        new_city, new_st, new_z5, new_z4 = US_CITY_ANCHORS[(i + 9) % len(US_CITY_ANCHORS)]
        old_street = cass_rows[i][0]
        new_street = cass_rows[(i + 9) % len(cass_rows)][0]
        move_dt = base_date - timedelta(days=30 + (i * 11) % 1350)
        ncoa_rows.append(
            (
                fake.first_name().upper(),
                fake.last_name().upper(),
                old_street,
                old_z5,
                new_street,
                new_city,
                new_st,
                new_z5,
                new_z4,
                move_dt,
            )
        )

    # 3. 120 Acxiom Vendor Suppression rows (60 DO_NOT_MAIL + 60 DECEASED)
    acxiom_rows: list[tuple[SuppressionListTypeEnum, str, str, str, str, str]] = []
    for i in range(120):
        ltype = SuppressionListTypeEnum.DO_NOT_MAIL if i < 60 else SuppressionListTypeEnum.DECEASED
        reason = "Acxiom DMA Opt-Out Registry (US)" if ltype == SuppressionListTypeEnum.DO_NOT_MAIL else "Acxiom SSA Death Master File (US)"
        _, _, z5, _ = US_CITY_ANCHORS[(i + 3) % len(US_CITY_ANCHORS)]
        acxiom_rows.append(
            (
                ltype,
                fake.first_name().upper(),
                fake.last_name().upper(),
                cass_rows[(i + 3) % len(cass_rows)][0],
                z5,
                reason,
            )
        )

    return cass_rows, ncoa_rows, acxiom_rows


def write_markdown_doc(
    cass_rows: list[tuple[str, str, str, str, str, bool, list[str]]],
    ncoa_rows: list[tuple[str, str, str, str, str, str, str, str, str, date]],
    acxiom_rows: list[tuple[SuppressionListTypeEnum, str, str, str, str, str]],
) -> Path:
    out_path = REPO_ROOT / "docs" / "architecture" / "US_REFERENCE_DATASETS.md"
    lines: list[str] = [
        "# US Reference & Vendor Compliance Datasets (USPS Publication 28 & Acxiom)",
        "",
        "This document lists the **US-standard reference datasets** used across MarketFlow's isolated **Acxiom Vendor RDS** (`address_reference`, `movers_reference`, `acxiom_suppression_feed`), generated deterministically by `backend/scripts/seed_cass_ncoa_acxiom_100plus.py`.",
        "",
        f"- **CASS / DPV (`address_reference`):** {len(cass_rows)} rows across all 50 US states + DC (USPS Pub 28 uppercase street suffixes, 5-digit ZIP + 4-digit ZIP+4, multi-unit DPV flags)",
        f"- **NCOALink (`movers_reference`):** {len(ncoa_rows)} rows (18/48-month forwarding windows with standardized old -> new USPS addresses)",
        f"- **Acxiom Global Compliance (`acxiom_suppression_feed`):** {len(acxiom_rows)} rows (60 `DO_NOT_MAIL` DMA opt-outs + 60 `DECEASED` SSA Death Master records)",
        "",
        "---",
        "",
        f"## 1. CASS / DPV Address Reference (`address_reference` — {len(cass_rows)} Rows)",
        "",
        "| # | `std_address_line_1` | `std_city` | `std_state` | `zip5` | `zip4` | `is_multi_unit` | `valid_units` |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for idx, (addr, city, st, z5, z4, multi, units) in enumerate(cass_rows, start=1):
        u_str = ", ".join(units) if units else "—"
        lines.append(f"| {idx} | `{addr}` | `{city}` | `{st}` | `{z5}` | `{z4}` | `{multi}` | `{u_str}` |")

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 2. NCOALink Movers Reference (`movers_reference` — {len(ncoa_rows)} Rows)",
            "",
            "| # | `std_first_name` | `std_last_name` | `old_std_address` | `old_zip5` | `new_address_line_1` | `new_city` | `new_state` | `new_zip5` | `new_zip4` | `move_date` |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for idx, (fn, ln, old_a, old_z, new_a, new_c, new_s, new_z5, new_z4, mv) in enumerate(ncoa_rows, start=1):
        lines.append(
            f"| {idx} | `{fn}` | `{ln}` | `{old_a}` | `{old_z}` | `{new_a}` | `{new_c}` | `{new_s}` | `{new_z5}` | `{new_z4}` | `{mv.isoformat()}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 3. Acxiom Vendor Suppression Feed (`acxiom_suppression_feed` — {len(acxiom_rows)} Rows)",
            "",
            "| # | `list_type` | `std_first_name` | `std_last_name` | `std_address_line_1` | `zip5` | `reason_detail` |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for idx, (ltype, fn, ln, addr, z5, reason) in enumerate(acxiom_rows, start=1):
        lines.append(f"| {idx} | `{ltype.value}` | `{fn}` | `{ln}` | `{addr}` | `{z5}` | {reason} |")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def seed_database(
    cass_rows: list[tuple[str, str, str, str, str, bool, list[str]]],
    ncoa_rows: list[tuple[str, str, str, str, str, str, str, str, str, date]],
    acxiom_rows: list[tuple[SuppressionListTypeEnum, str, str, str, str, str]],
) -> None:
    db = SessionLocal()
    acx = AcxiomSessionLocal()
    try:
        admin = db.query(User).filter_by(role=RoleEnum.ADMIN).first() or db.query(User).first()
        admin_id = admin.id if admin else 1

        cass_ds = (
            acx.query(ReferenceDataset)
            .filter(
                ReferenceDataset.dataset_type == ReferenceDatasetTypeEnum.ADDRESS_CASS,
                ReferenceDataset.status == ReferenceDatasetStatusEnum.ACTIVE,
            )
            .first()
        )
        if cass_ds is None:
            cass_ds = ReferenceDataset(
                dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
                version=1,
                name="USPS CASS Publication 28 Expanded (150+ US Rows)",
                record_count=len(cass_rows),
                status=ReferenceDatasetStatusEnum.ACTIVE,
                uploaded_by_user_id=admin_id,
            )
            acx.add(cass_ds)
            acx.flush()
        else:
            cass_ds.record_count = (cass_ds.record_count or 0) + len(cass_rows)

        acx.add_all(
            [
                AddressReference(
                    dataset_id=cass_ds.id,
                    std_address_line_1=addr,
                    std_city=city,
                    std_state=st,
                    zip5=z5,
                    zip4=z4,
                    is_multi_unit=multi,
                    valid_units=units,
                )
                for addr, city, st, z5, z4, multi, units in cass_rows
            ]
        )

        ncoa_ds = (
            acx.query(ReferenceDataset)
            .filter(
                ReferenceDataset.dataset_type == ReferenceDatasetTypeEnum.MOVERS_NCOA,
                ReferenceDataset.status == ReferenceDatasetStatusEnum.ACTIVE,
            )
            .first()
        )
        if ncoa_ds is None:
            ncoa_ds = ReferenceDataset(
                dataset_type=ReferenceDatasetTypeEnum.MOVERS_NCOA,
                version=1,
                name="USPS NCOALink 48-Month Expanded (120+ US Rows)",
                record_count=len(ncoa_rows),
                status=ReferenceDatasetStatusEnum.ACTIVE,
                uploaded_by_user_id=admin_id,
            )
            acx.add(ncoa_ds)
            acx.flush()
        else:
            ncoa_ds.record_count = (ncoa_ds.record_count or 0) + len(ncoa_rows)
        acx.add_all(
            [
                MoversReference(
                    dataset_id=ncoa_ds.id,
                    std_first_name=fn,
                    std_last_name=ln,
                    old_std_address=old_a,
                    old_zip5=old_z,
                    new_address_line_1=new_a,
                    new_city=new_c,
                    new_state=new_s,
                    new_zip5=new_z5,
                    new_zip4=new_z4,
                    move_date=mv,
                )
                for fn, ln, old_a, old_z, new_a, new_c, new_s, new_z5, new_z4, mv in ncoa_rows
            ]
        )

        acx.add_all(
            [
                AcxiomSuppressionFeed(
                    list_type=ltype,
                    std_first_name=fn,
                    std_last_name=ln,
                    std_address_line_1=addr,
                    zip5=z5,
                    reason_detail=reason,
                )
                for ltype, fn, ln, addr, z5, reason in acxiom_rows
            ]
        )
        acx.commit()
        print(f"Seeded {len(cass_rows)} CASS, {len(ncoa_rows)} NCOALink, and {len(acxiom_rows)} Acxiom rows.")
    finally:
        db.close()
        acx.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-md", action="store_true", help="Write docs/architecture/US_REFERENCE_DATASETS.md")
    parser.add_argument("--skip-db", action="store_true", help="Only write markdown without connecting to DB")
    args = parser.parse_args()

    cass_rows, ncoa_rows, acxiom_rows = build_datasets()
    if args.write_md:
        path = write_markdown_doc(cass_rows, ncoa_rows, acxiom_rows)
        print(f"Wrote {path}")
    if not args.skip_db:
        seed_database(cass_rows, ncoa_rows, acxiom_rows)


if __name__ == "__main__":
    main()
