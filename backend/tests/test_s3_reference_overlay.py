import io
import uuid

import polars as pl

from app.core.config import get_settings
from app.db.init_db import init_db
from app.db.session import SessionLocal
from app.services.run_service import (
    _load_active_address_ref_df,
    _load_active_movers_ref_df,
    _load_seed_decoy_addresses,
)
from app.services.storage import get_storage_backend


def test_s3_reference_overlay_merges_cass_and_ncoa_with_rds() -> None:
    settings = get_settings()
    init_db()
    db = SessionLocal()
    store = get_storage_backend()
    cass_key = f"cass/test_overlay_{uuid.uuid4().hex[:8]}.csv"
    ncoa_key = f"ncoa/test_overlay_{uuid.uuid4().hex[:8]}.parquet"
    try:
        base_cass = _load_active_address_ref_df(db)
        base_ncoa = _load_active_movers_ref_df(db)

        cass_csv = (
            "std_address_line_1,std_city,std_state,zip5,zip4,is_multi_unit\n"
            "999 S3 OVERLAY BLVD,AUSTIN,TX,78799,1234,false\n"
        ).encode("utf-8")
        store.put_bytes(settings.s3_bucket_reference, cass_key, cass_csv, content_type="text/csv")

        ncoa_df = pl.DataFrame(
            {
                "std_first_name": ["OVERLAY"],
                "std_last_name": ["MOVER"],
                "old_std_address": ["999 OLD S3 RD"],
                "old_zip5": ["78799"],
                "new_address_line_1": ["100 NEW S3 AVE"],
                "new_city": ["DALLAS"],
                "new_state": ["TX"],
                "new_zip5": ["75201"],
                "new_zip4": ["0001"],
                "move_date": ["2026-10-01"],
            }
        )
        buf = io.BytesIO()
        ncoa_df.write_parquet(buf)
        store.put_bytes(settings.s3_bucket_reference, ncoa_key, buf.getvalue(), content_type="application/octet-stream")

        merged_cass = _load_active_address_ref_df(db)
        merged_ncoa = _load_active_movers_ref_df(db)

        assert merged_cass.height >= base_cass.height + 1
        assert merged_cass.filter(pl.col("std_address_line_1") == "999 S3 OVERLAY BLVD").height == 1

        assert merged_ncoa.height >= base_ncoa.height + 1
        assert merged_ncoa.filter(pl.col("std_last_name") == "MOVER").height == 1
    finally:
        store.delete_object(settings.s3_bucket_reference, cass_key)
        store.delete_object(settings.s3_bucket_reference, ncoa_key)
        db.close()


def test_seed_decoy_merges_rds_and_s3_bucket() -> None:
    settings = get_settings()
    init_db()
    db = SessionLocal()
    store = get_storage_backend()
    seed_key = f"seeds/test_seed_{uuid.uuid4().hex[:8]}.csv"
    try:
        base_seeds = _load_seed_decoy_addresses(db, partner_id=1, limit=50)
        seed_csv = (
            "partner_id,first_name,last_name,address_line_1,city,state,zip5,seed_tag\n"
            ",FMG,POSTAL,777 FMG SEED WAY,CHICAGO,IL,60601,FMG_S3_01\n"
            "99999,OTHER,BANK,888 OTHER ST,MIAMI,FL,33131,SKIP_ME\n"
        ).encode("utf-8")
        store.put_bytes(settings.s3_bucket_seed_decoy, seed_key, seed_csv, content_type="text/csv")

        merged = _load_seed_decoy_addresses(db, partner_id=1, limit=50)
        addrs = {s.address_line_1 for s in merged}
        assert len(merged) == len(base_seeds) + 1
        assert "777 FMG SEED WAY" in addrs
        assert "888 OTHER ST" not in addrs
    finally:
        store.delete_object(settings.s3_bucket_seed_decoy, seed_key)
        db.close()
