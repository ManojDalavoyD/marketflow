"""
MarketFlow Synthetic Data Generator (MF-53 / MF-54).

Generates >= 1,000,000 prospect records across 5 distinct partner layouts,
plus CASS Address Reference, NCOA Movers Reference, and Suppression lists,
with deliberately planted defects and an exact JSON manifest.
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path
import random

from faker import Faker
import polars as pl

PARTNER_SPECS = [
    {
        "code": "BANK_A",
        "rows": 210_000,
        "layout": {"ID": "external_customer_id", "FNAME": "first_name", "LNAME": "last_name", "ADDR1": "address_line_1", "CITY": "city", "ST": "state", "ZIP": "zip", "DOB": "dob"},
        "bad_zip_pct": 0.01,
        "junk_pct": 0.005,
        "undeliverable_pct": 0.02,
        "ncoa_pct": 0.02,
        "dup_pct": 0.02,
        "supp_pct": 0.02,
        "ny_pct": 0.01,
        "expected_tolerance": "OK",
    },
    {
        "code": "BANK_B",
        "rows": 210_000,
        "layout": {"CUST_REF": "external_customer_id", "FIRST": "first_name", "LAST": "last_name", "STREET": "address_line_1", "TOWN": "city", "STATE_CD": "state", "POSTAL": "zip", "BIRTH_DT": "dob"},
        "bad_zip_pct": 0.01,
        "junk_pct": 0.01,
        "undeliverable_pct": 0.02,
        "ncoa_pct": 0.03,
        "dup_pct": 0.015,
        "supp_pct": 0.02,
        "ny_pct": 0.01,
        "expected_tolerance": "OK",
    },
    {
        "code": "BANK_C",
        "rows": 210_000,
        "layout": {"MEMBER_ID": "external_customer_id", "GIVEN_NAME": "first_name", "SURNAME": "last_name", "LINE1": "address_line_1", "CITY_NM": "city", "ST_CD": "state", "ZIP_CODE": "zip", "DOB_ISO": "dob"},
        "bad_zip_pct": 0.01,
        "junk_pct": 0.005,
        "undeliverable_pct": 0.06,  # Triggers WARNING (5% <= 6% < 8%)
        "ncoa_pct": 0.02,
        "dup_pct": 0.02,
        "supp_pct": 0.02,
        "ny_pct": 0.01,
        "expected_tolerance": "WARNING",
    },
    {
        "code": "BANK_D",
        "rows": 210_000,
        "layout": {"ACCOUNT_NO": "external_customer_id", "F_NAME": "first_name", "L_NAME": "last_name", "ADDR_LINE_1": "address_line_1", "CITY": "city", "STATE": "state", "ZIP5": "zip", "DOB": "dob"},
        "bad_zip_pct": 0.01,
        "junk_pct": 0.01,
        "undeliverable_pct": 0.12,  # Triggers STOP (12% >= 8% -> NEEDS_REVIEW)
        "ncoa_pct": 0.02,
        "dup_pct": 0.02,
        "supp_pct": 0.02,
        "ny_pct": 0.01,
        "expected_tolerance": "STOP",
    },
    {
        "code": "BANK_E",
        "rows": 210_000,
        "layout": {"PROSPECT_ID": "external_customer_id", "FIRST_NAME": "first_name", "LAST_NAME": "last_name", "ADDRESS": "address_line_1", "CITY": "city", "STATE": "state", "ZIP": "zip", "DOB": "dob"},
        "bad_zip_pct": 0.01,
        "junk_pct": 0.005,
        "undeliverable_pct": 0.02,
        "ncoa_pct": 0.02,
        "dup_pct": 0.04,
        "supp_pct": 0.03,
        "ny_pct": 0.05,
        "expected_tolerance": "OK",
    },
]

US_LOCATIONS = [
    ("CHICAGO", "IL", "60601"),
    ("SPRINGFIELD", "IL", "62701"),
    ("AUSTIN", "TX", "78701"),
    ("DALLAS", "TX", "75201"),
    ("MIAMI", "FL", "33101"),
    ("ORLANDO", "FL", "32801"),
    ("PHOENIX", "AZ", "85001"),
    ("COLUMBUS", "OH", "43201"),
    ("CHARLOTTE", "NC", "28201"),
    ("SEATTLE", "WA", "98101"),
]


def generate_all(output_dir: Path, seed: int = 42, scale_factor: float = 1.0) -> dict:
    """Generate synthetic partner files, reference tables, and planted-error manifest."""
    output_dir.mkdir(parents=True, exist_ok=True)
    fake = Faker("en_US")
    Faker.seed(seed)
    rng = random.Random(seed)

    # 1. Build reusable Faker pools for fast 1M+ generation
    first_names = [fake.first_name().upper() for _ in range(500)]
    last_names = [fake.last_name().upper() for _ in range(500)]
    streets = [f"{100 + i} {rng.choice(['N MAIN ST', 'S OAK AVE', 'E ELM RD', 'W PINE BLVD', 'MAPLE LN'])}" for i in range(400)]

    # 2. Address Reference Table (CASS)
    addr_ref_rows = []
    for st_addr in streets:
        city, state, zip5 = rng.choice(US_LOCATIONS)
        addr_ref_rows.append(
            {
                "std_address_line_1": st_addr,
                "std_city": city,
                "std_state": state,
                "zip5": zip5,
                "zip4": f"{rng.randint(1000, 9999)}",
                "is_multi_unit": False,
            }
        )
    # Include NY reference row for regulatory exclusion testing
    addr_ref_rows.append(
        {
            "std_address_line_1": "500 BROADWAY",
            "std_city": "NEW YORK",
            "std_state": "NY",
            "zip5": "10012",
            "zip4": "3333",
            "is_multi_unit": False,
        }
    )
    addr_ref_df = pl.DataFrame(addr_ref_rows).unique(subset=["std_address_line_1", "std_city", "std_state", "zip5"])
    addr_ref_df.write_parquet(output_dir / "address_reference.parquet")

    # 3. Movers Reference Table (NCOA) - 50 known movers
    movers_rows = []
    movers_src_meta = []
    valid_refs = addr_ref_df.filter(pl.col("std_state") != "NY").to_dicts()
    for i in range(50):
        src = valid_refs[i % len(valid_refs)]
        dst = valid_refs[(i + 7) % len(valid_refs)]
        movers_src_meta.append(src)
        movers_rows.append(
            {
                "std_first_name": first_names[i],
                "std_last_name": last_names[i],
                "old_std_address": src["std_address_line_1"],
                "old_zip5": src["zip5"],
                "new_address_line_1": dst["std_address_line_1"],
                "new_city": dst["std_city"],
                "new_state": dst["std_state"],
                "new_zip5": dst["zip5"],
                "new_zip4": dst["zip4"],
                "move_date": date.today() - timedelta(days=90),
            }
        )
    movers_df = pl.DataFrame(movers_rows)
    movers_df.write_parquet(output_dir / "movers_reference.parquet")

    # 4. Suppression Reference - 40 known deceased/DNM keys
    supp_rows = []
    for i in range(50, 90):
        ref = valid_refs[i % len(valid_refs)]
        supp_rows.append(
            {
                "match_key": f"{first_names[i]}|{last_names[i]}|{ref['std_address_line_1']}|{ref['zip5']}",
                "reason_code": "SUPP_DECEASED" if i % 2 == 0 else "SUPP_DO_NOT_MAIL",
            }
        )
    supp_df = pl.DataFrame(supp_rows)
    supp_df.write_parquet(output_dir / "suppression_reference.parquet")

    # 5. Generate Partner Files + Exact Planted Error Manifest
    manifest = {"total_records": 0, "partners": {}}

    for spec in PARTNER_SPECS:
        n = int(spec["rows"] * scale_factor)
        inv_layout = {v: k for k, v in spec["layout"].items()}

        n_bad_zip = int(n * spec["bad_zip_pct"])
        n_junk = int(n * spec["junk_pct"])
        n_undeliv = int(n * spec["undeliverable_pct"])
        n_ncoa = int(n * spec["ncoa_pct"])
        n_dup = int(n * spec["dup_pct"])
        n_supp = int(n * spec["supp_pct"])
        n_ny = int(n * spec["ny_pct"])

        ext_ids, fns, lns, addrs, cities, states, zips, dobs = [], [], [], [], [], [], [], []
        for idx in range(n):
            ext_ids.append(f"{spec['code']}_{idx + 1}")
            if idx < n_bad_zip:
                ref = valid_refs[idx % len(valid_refs)]
                fns.append(first_names[idx % 500])
                lns.append(last_names[idx % 500])
                addrs.append(ref["std_address_line_1"])
                cities.append(ref["std_city"])
                states.append(ref["std_state"])
                zips.append("BADZP")
            elif idx < n_bad_zip + n_junk:
                ref = valid_refs[idx % len(valid_refs)]
                fns.append("TEST")
                lns.append(last_names[idx % 500])
                addrs.append(ref["std_address_line_1"])
                cities.append(ref["std_city"])
                states.append(ref["std_state"])
                zips.append(ref["zip5"])
            elif idx < n_bad_zip + n_junk + n_undeliv:
                fns.append(first_names[idx % 500])
                lns.append(last_names[idx % 500])
                addrs.append("99999 UNDELIVERABLE GHOST LN")
                cities.append("NOWHERE")
                states.append("IL")
                zips.append("60601")
            elif idx < n_bad_zip + n_junk + n_undeliv + n_ncoa:
                m_idx = idx % len(movers_rows)
                m = movers_rows[m_idx]
                src = movers_src_meta[m_idx]
                fns.append(m["std_first_name"])
                lns.append(m["std_last_name"])
                addrs.append(m["old_std_address"])
                cities.append(src["std_city"])
                states.append(src["std_state"])
                zips.append(m["old_zip5"])
            elif idx < n_bad_zip + n_junk + n_undeliv + n_ncoa + n_supp:
                s_idx = 50 + (idx % 40)
                ref = valid_refs[s_idx % len(valid_refs)]
                fns.append(first_names[s_idx])
                lns.append(last_names[s_idx])
                addrs.append(ref["std_address_line_1"])
                cities.append(ref["std_city"])
                states.append(ref["std_state"])
                zips.append(ref["zip5"])
            elif idx < n_bad_zip + n_junk + n_undeliv + n_ncoa + n_supp + n_ny:
                fns.append(f"NYFIRST{idx}")
                lns.append(last_names[idx % 500])
                addrs.append("500 BROADWAY")
                cities.append("NEW YORK")
                states.append("NY")
                zips.append("10012")
            elif idx < n_bad_zip + n_junk + n_undeliv + n_ncoa + n_supp + n_ny + n_dup:
                # Duplicate of a clean base record at index n - 1
                ref = valid_refs[0]
                fns.append("CLEANFIRST")
                lns.append("CLEANLAST")
                addrs.append(ref["std_address_line_1"])
                cities.append(ref["std_city"])
                states.append(ref["std_state"])
                zips.append(ref["zip5"])
            else:
                ref = valid_refs[idx % len(valid_refs)]
                fns.append(f"PROSPECT{idx}")
                lns.append(last_names[idx % 500])
                addrs.append(ref["std_address_line_1"])
                cities.append(ref["std_city"])
                states.append(ref["std_state"])
                zips.append(ref["zip5"])
            dobs.append("1982-06-15")

        df = pl.DataFrame(
            {
                inv_layout["external_customer_id"]: ext_ids,
                inv_layout["first_name"]: fns,
                inv_layout["last_name"]: lns,
                inv_layout["address_line_1"]: addrs,
                inv_layout["city"]: cities,
                inv_layout["state"]: states,
                inv_layout["zip"]: zips,
                inv_layout["dob"]: dobs,
            }
        )
        out_path = output_dir / f"{spec['code'].lower()}_prospects.csv"
        df.write_csv(out_path)

        manifest["total_records"] += n
        manifest["partners"][spec["code"]] = {
            "file": out_path.name,
            "rows": n,
            "planted": {
                "bad_zip": n_bad_zip,
                "junk_value": n_junk,
                "undeliverable_cass": n_undeliv,
                "ncoa_movers": n_ncoa,
                "suppression_list": n_supp,
                "ny_regulatory_exclusion": n_ny,
                "duplicates": n_dup,
            },
            "expected_tolerance": spec["expected_tolerance"],
        }

    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate 1M+ synthetic MarketFlow records")
    parser.add_argument("--out", default="data/synthetic", help="Output directory")
    parser.add_argument("--scale", type=float, default=1.0, help="Scale factor (1.0 = 1,050,000 rows)")
    args = parser.parse_args()
    result = generate_all(Path(args.out), scale_factor=args.scale)
    print(f"Generated {result['total_records']:,} records across {len(result['partners'])} partners.")
