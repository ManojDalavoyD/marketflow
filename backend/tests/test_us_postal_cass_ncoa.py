from datetime import date, timedelta

import polars as pl

from app.pipeline.engine import (
    step_intake_and_map,
    step_ncoa,
    step_standardise_and_cass,
    step_validate,
)


def test_cass_enriches_missing_zip_and_normalises_us_state_and_street() -> None:
    raw_csv = (
        "FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        "Alice,Smith,500 northwest parkway apartment 2b,Springfield,Illinois,,1985-04-12\n"
        "Bob,Jones,120 Oak Court,,TX,78701,1982-01-10\n"
        "Bad,Zip,100 Main Street,Chicago,IL,ABCDE,1990-01-01\n"
    ).encode("utf-8")

    col_map = {
        "FNAME": "first_name",
        "LNAME": "last_name",
        "ADDR1": "address_line_1",
        "CITY": "city",
        "ST": "state",
        "ZIP": "zip",
        "DOB": "dob",
    }
    df = step_intake_and_map(raw_csv, "csv", col_map, ["FNAME", "LNAME", "ADDR1"])
    df, val_reasons = step_validate(df, {"min_age": 18, "max_age": 85})
    assert val_reasons == {"VAL_INVALID_ZIP": 1}

    addr_ref = pl.DataFrame(
        [
            {
                "std_address_line_1": "500 NW PKWY APT 2B",
                "std_city": "SPRINGFIELD",
                "std_state": "IL",
                "zip5": "62701",
                "zip4": "4455",
                "is_multi_unit": False,
            },
            {
                "std_address_line_1": "120 OAK CT",
                "std_city": "AUSTIN",
                "std_state": "TX",
                "zip5": "78701",
                "zip4": "8899",
                "is_multi_unit": False,
            },
        ]
    )

    df, cass_reasons, changed = step_standardise_and_cass(df, addr_ref, {"reject_missing_unit": False})
    assert cass_reasons == {}
    assert changed == 2

    rows = {r["std_first_name"]: r for r in df.iter_rows(named=True)}
    assert rows["ALICE"]["std_state"] == "IL"
    assert rows["ALICE"]["std_address_line_1"] == "500 NW PKWY APT 2B"
    assert rows["ALICE"]["zip5"] == "62701"
    assert rows["ALICE"]["zip4"] == "4455"
    assert rows["ALICE"]["dpv_status"] == "confirmed"

    assert rows["BOB"]["std_city"] == "AUSTIN"
    assert rows["BOB"]["std_address_line_1"] == "120 OAK CT"
    assert rows["BOB"]["zip4"] == "8899"
    assert rows["BOB"]["dpv_status"] == "confirmed"


def test_ncoa_updates_moved_person_to_current_address_and_keeps_old() -> None:
    raw_csv = (
        "FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        "John,Doe,100 North Main Street,Chicago,Illinois,60601,1980-05-10\n"
    ).encode("utf-8")
    col_map = {
        "FNAME": "first_name",
        "LNAME": "last_name",
        "ADDR1": "address_line_1",
        "CITY": "city",
        "ST": "state",
        "ZIP": "zip",
        "DOB": "dob",
    }
    df = step_intake_and_map(raw_csv, "csv", col_map, ["FNAME", "LNAME", "ADDR1"])
    df, _ = step_validate(df, {})
    addr_ref = pl.DataFrame(
        [
            {
                "std_address_line_1": "100 N MAIN ST",
                "std_city": "CHICAGO",
                "std_state": "IL",
                "zip5": "60601",
                "zip4": "1111",
                "is_multi_unit": False,
            }
        ]
    )
    df, _, _ = step_standardise_and_cass(df, addr_ref, {})
    movers_ref = pl.DataFrame(
        [
            {
                "std_first_name": "JOHN",
                "std_last_name": "DOE",
                "old_std_address": "100 N MAIN ST",
                "old_zip5": "60601",
                "new_address_line_1": "777 SUNSET BLVD",
                "new_city": "LOS ANGELES",
                "new_state": "CA",
                "new_zip5": "90028",
                "new_zip4": "3344",
                "move_date": date.today() - timedelta(days=30),
            }
        ]
    )
    df, ncoa_reasons, moved_cnt = step_ncoa(df, movers_ref, {"ncoa_move_window_months": 48})
    assert moved_cnt == 1
    assert ncoa_reasons == {"NCOA_MOVED": 1}
    row = df.to_dicts()[0]
    assert row["old_address_line_1"] == "100 N MAIN ST"
    assert row["std_address_line_1"] == "777 SUNSET BLVD"
    assert row["std_state"] == "CA"
    assert row["zip5"] == "90028"
    assert row["zip4"] == "3344"
