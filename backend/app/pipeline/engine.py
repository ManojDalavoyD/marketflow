import io
import re
from datetime import date, timedelta
from typing import Any

import polars as pl

VALID_US_STATES: frozenset[str] = frozenset(
    {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
        "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
        "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
        "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
        "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC",
    }
)

US_STATE_NAME_TO_CODE: dict[str, str] = {
    "ALABAMA": "AL", "ALASKA": "AK", "ARIZONA": "AZ", "ARKANSAS": "AR",
    "CALIFORNIA": "CA", "COLORADO": "CO", "CONNECTICUT": "CT", "DELAWARE": "DE",
    "FLORIDA": "FL", "GEORGIA": "GA", "HAWAII": "HI", "IDAHO": "ID",
    "ILLINOIS": "IL", "INDIANA": "IN", "IOWA": "IA", "KANSAS": "KS",
    "KENTUCKY": "KY", "LOUISIANA": "LA", "MAINE": "ME", "MARYLAND": "MD",
    "MASSACHUSETTS": "MA", "MICHIGAN": "MI", "MINNESOTA": "MN", "MISSISSIPPI": "MS",
    "MISSOURI": "MO", "MONTANA": "MT", "NEBRASKA": "NE", "NEVADA": "NV",
    "NEW HAMPSHIRE": "NH", "NEW JERSEY": "NJ", "NEW MEXICO": "NM", "NEW YORK": "NY",
    "NORTH CAROLINA": "NC", "NORTH DAKOTA": "ND", "OHIO": "OH", "OKLAHOMA": "OK",
    "OREGON": "OR", "PENNSYLVANIA": "PA", "RHODE ISLAND": "RI", "SOUTH CAROLINA": "SC",
    "SOUTH DAKOTA": "SD", "TENNESSEE": "TN", "TEXAS": "TX", "UTAH": "UT",
    "VERMONT": "VT", "VIRGINIA": "VA", "WASHINGTON": "WA", "WEST VIRGINIA": "WV",
    "WISCONSIN": "WI", "WYOMING": "WY", "DISTRICT OF COLUMBIA": "DC",
}

STREET_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\bNORTHEAST\b", "NE"),
    (r"\bNORTHWEST\b", "NW"),
    (r"\bSOUTHEAST\b", "SE"),
    (r"\bSOUTHWEST\b", "SW"),
    (r"\bNORTH\b", "N"),
    (r"\bSOUTH\b", "S"),
    (r"\bEAST\b", "E"),
    (r"\bWEST\b", "W"),
    (r"\bSTREET\b", "ST"),
    (r"\bAVENUE\b", "AVE"),
    (r"\bBOULEVARD\b", "BLVD"),
    (r"\bPARKWAY\b", "PKWY"),
    (r"\bHIGHWAY\b", "HWY"),
    (r"\bROAD\b", "RD"),
    (r"\bDRIVE\b", "DR"),
    (r"\bLANE\b", "LN"),
    (r"\bCOURT\b", "CT"),
    (r"\bCIRCLE\b", "CIR"),
    (r"\bPLACE\b", "PL"),
    (r"\bTERRACE\b", "TER"),
    (r"\bTRAIL\b", "TRL"),
    (r"\bAPARTMENT\b", "APT"),
    (r"\bSUITE\b", "STE"),
    (r"\bBUILDING\b", "BLDG"),
    (r"\bFLOOR\b", "FL"),
    (r"#\s*", "APT "),
]


class IntakeError(Exception):
    """Raised when an incoming file fails intake checks."""

    def __init__(self, reason_code: str, detail: str) -> None:
        self.reason_code = reason_code
        self.detail = detail
        super().__init__(f"{reason_code}: {detail}")


def _normalise_text_py(val: str | None) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"\s+", " ", val.strip().upper())
    return cleaned


def _normalise_address_py(val: str | None) -> str:
    text = _normalise_text_py(val)
    for pattern, repl in STREET_REPLACEMENTS:
        text = re.sub(pattern, repl, text)
    return re.sub(r"\s+", " ", text).strip()


def _normalise_state_py(val: str | None) -> str:
    text = _normalise_text_py(val)
    if text in VALID_US_STATES:
        return text
    return US_STATE_NAME_TO_CODE.get(text, text)


def step_intake_and_map(
    raw_bytes: bytes,
    file_format: str,
    column_map: dict[str, str],
    mandatory_source_columns: list[str],
    *,
    delimiter: str = ",",
    encoding: str = "utf-8",
    expected_column_count: int = 0,
    max_size_mb: int = 0,
    source_filename: str | None = None,
    file_name_pattern: str | None = None,
) -> pl.DataFrame:
    """Read CSV/Excel bytes as strings, validate intake constraints, and map to canonical columns."""
    if not raw_bytes:
        raise IntakeError("INTAKE_EMPTY_FILE", "Uploaded file is 0 bytes")
    if max_size_mb and max_size_mb > 0 and len(raw_bytes) > int(max_size_mb) * 1024 * 1024:
        raise IntakeError(
            "INTAKE_FILE_TOO_LARGE",
            f"File size {len(raw_bytes) / (1024 * 1024):.2f} MB exceeds limit of {max_size_mb} MB",
        )
    if file_name_pattern and source_filename:
        if not re.match(file_name_pattern, source_filename, flags=re.IGNORECASE):
            raise IntakeError(
                "INTAKE_FILENAME_INVALID",
                f"Filename '{source_filename}' does not match pattern '{file_name_pattern}'",
            )

    pl_encoding = "utf8-lossy" if str(encoding).lower() in ("utf-8", "utf8", "utf8-lossy") else str(encoding)
    sep = delimiter if delimiter and len(delimiter) == 1 else ","

    try:
        if file_format == "csv":
            df = pl.read_csv(
                io.BytesIO(raw_bytes),
                separator=sep,
                encoding=pl_encoding if pl_encoding == "utf8-lossy" else "utf8-lossy",
                infer_schema_length=0,
                null_values=["", "NULL", "null"],
            )
        elif file_format == "xlsx":
            df = pl.read_excel(io.BytesIO(raw_bytes))
            df = df.with_columns([pl.col(c).cast(pl.Utf8) for c in df.columns])
        else:
            raise IntakeError("INTAKE_UNSUPPORTED_FORMAT", f"Unsupported format: {file_format}")
    except IntakeError:
        raise
    except Exception as exc:
        raise IntakeError("INTAKE_CORRUPT_FILE", f"Unable to parse {file_format}: {exc}") from exc

    if df.height == 0:
        raise IntakeError("INTAKE_EMPTY_FILE", "File contains header but 0 data rows")
    if expected_column_count and int(expected_column_count) > 0 and len(df.columns) != int(expected_column_count):
        raise IntakeError(
            "INTAKE_COLUMN_COUNT_MISMATCH",
            f"Expected {expected_column_count} columns, found {len(df.columns)}",
        )

    missing_cols = [c for c in mandatory_source_columns if c not in df.columns]
    if missing_cols:
        raise IntakeError(
            "INTAKE_MISSING_COLUMN",
            f"Missing mandatory columns: {', '.join(missing_cols)}",
        )

    rename_dict = {src: dst for src, dst in column_map.items() if src in df.columns}
    df = df.rename(rename_dict)
    df = df.with_row_index(name="source_row_id", offset=1)

    canonical_cols = [
        "external_customer_id",
        "first_name",
        "middle_name",
        "last_name",
        "name_prefix",
        "name_suffix",
        "address_line_1",
        "address_line_2",
        "city",
        "state",
        "zip",
        "dob",
        "age",
        "email",
        "phone",
        "partner_record_date",
    ]
    missing_exprs = [
        (pl.lit(None).cast(pl.Int32) if c == "age" else pl.lit(None).cast(pl.Utf8)).alias(c)
        for c in canonical_cols
        if c not in df.columns
    ]
    if missing_exprs:
        df = df.with_columns(missing_exprs)

    return df.with_columns(
        pl.lit("ACTIVE").alias("_status"),
        pl.lit(None).cast(pl.Utf8).alias("_reason_code"),
        pl.lit(False).alias("_changed"),
    )


def step_validate(df: pl.DataFrame, validation_cfg: dict[str, Any]) -> tuple[pl.DataFrame, dict[str, int]]:
    """Validate required fields, junk tokens, ZIP, US state, DOB, and configurable age bounds."""
    min_age = int(validation_cfg.get("min_age", 18))
    max_age = int(validation_cfg.get("max_age", 85))
    reject_missing_required = bool(validation_cfg.get("reject_missing_required", True))
    reject_junk_values = bool(validation_cfg.get("reject_junk_values", True))
    validate_zip_format = bool(validation_cfg.get("validate_zip_format", True))
    validate_us_state = bool(validation_cfg.get("validate_us_state", True))
    reject_future_dob = bool(validation_cfg.get("reject_future_dob", True))
    junk_tokens = [str(t).upper().strip() for t in validation_cfg.get("junk_tokens", ["TEST", "N/A", "UNKNOWN"]) if str(t).strip()]
    date_format = str(validation_cfg.get("date_format") or "%Y-%m-%d")
    today = date.today()

    # Derive age from dob if age is missing (try configured date_format first, then ISO/US fallbacks)
    df = df.with_columns(
        pl.coalesce(
            [
                pl.col("dob").str.to_date(date_format, strict=False),
                pl.col("dob").str.to_date("%Y-%m-%d", strict=False),
                pl.col("dob").str.to_date("%m/%d/%Y", strict=False),
            ]
        ).alias("_dob_parsed"),
        pl.col("age").cast(pl.Int32, strict=False).alias("_age_num"),
    )
    df = df.with_columns(
        pl.when(pl.col("_age_num").is_null() & pl.col("_dob_parsed").is_not_null())
        .then(((pl.lit(today) - pl.col("_dob_parsed")).dt.total_days() // 365).cast(pl.Int32))
        .otherwise(pl.col("_age_num"))
        .alias("_effective_age")
    )

    df = df.with_columns(
        pl.col("state").map_elements(_normalise_state_py, return_dtype=pl.Utf8).alias("_norm_state")
    )

    has_zip = pl.col("zip").is_not_null() & (pl.col("zip").str.strip_chars() != "")
    has_state = pl.col("_norm_state") != ""

    reason_expr = (
        pl.when(
            pl.lit(reject_missing_required)
            & (
                pl.col("first_name").is_null()
                | (pl.col("first_name").str.strip_chars() == "")
                | pl.col("last_name").is_null()
                | (pl.col("last_name").str.strip_chars() == "")
                | pl.col("address_line_1").is_null()
                | (pl.col("address_line_1").str.strip_chars() == "")
            )
        )
        .then(pl.lit("VAL_MISSING_REQUIRED"))
        .when(
            pl.lit(reject_junk_values and len(junk_tokens) > 0)
            & (
                pl.col("first_name").str.to_uppercase().str.strip_chars().is_in(junk_tokens)
                | pl.col("last_name").str.to_uppercase().str.strip_chars().is_in(junk_tokens)
                | pl.col("address_line_1").str.to_uppercase().str.strip_chars().is_in(junk_tokens)
            )
        )
        .then(pl.lit("VAL_JUNK_VALUE"))
        .when(pl.lit(validate_zip_format) & has_zip & (~pl.col("zip").str.strip_chars().str.contains(r"^\d{5}(-\d{4})?$")))
        .then(pl.lit("VAL_INVALID_ZIP"))
        .when(pl.lit(validate_us_state) & has_state & (~pl.col("_norm_state").is_in(list(VALID_US_STATES))))
        .then(pl.lit("VAL_INVALID_STATE"))
        .when(pl.lit(reject_future_dob) & pl.col("_dob_parsed").is_not_null() & (pl.col("_dob_parsed") >= pl.lit(today)))
        .then(pl.lit("VAL_FUTURE_DOB"))
        .when(
            pl.col("_effective_age").is_not_null()
            & ((pl.col("_effective_age") < min_age) | (pl.col("_effective_age") > max_age))
        )
        .then(pl.lit("VAL_AGE_OUT_OF_RANGE"))
        .otherwise(pl.lit(None))
    )

    df = df.with_columns(reason_expr.alias("_val_reason"))
    df = df.with_columns(
        pl.when(pl.col("_val_reason").is_not_null())
        .then(pl.lit("REJECTED"))
        .otherwise(pl.col("_status"))
        .alias("_status"),
        pl.coalesce([pl.col("_reason_code"), pl.col("_val_reason")]).alias("_reason_code"),
    )

    rejected = df.filter(pl.col("_val_reason").is_not_null())
    reason_counts = {
        row["_val_reason"]: int(row["len"])
        for row in rejected.group_by("_val_reason").len().iter_rows(named=True)
    }
    return df, reason_counts


def step_standardise_and_cass(
    df: pl.DataFrame,
    address_ref_df: pl.DataFrame,
    postal_cfg: dict[str, Any],
) -> tuple[pl.DataFrame, dict[str, int], int]:
    """Normalise names/addresses and simulate CASS/DPV + ZIP+4 lookup."""
    reject_missing_unit = bool(postal_cfg.get("reject_missing_unit", False))
    require_dpv_confirmed = bool(postal_cfg.get("require_dpv_confirmed", True))

    df = df.with_columns(
        pl.col("first_name").map_elements(_normalise_text_py, return_dtype=pl.Utf8).fill_null("").alias("std_first_name"),
        pl.col("last_name").map_elements(_normalise_text_py, return_dtype=pl.Utf8).fill_null("").alias("std_last_name"),
        pl.col("address_line_1").map_elements(_normalise_address_py, return_dtype=pl.Utf8).fill_null("").alias("std_address_line_1"),
        pl.col("address_line_2").map_elements(_normalise_address_py, return_dtype=pl.Utf8).fill_null("").alias("std_address_line_2"),
        pl.col("city").map_elements(_normalise_text_py, return_dtype=pl.Utf8).fill_null("").alias("std_city"),
        pl.col("state").map_elements(_normalise_state_py, return_dtype=pl.Utf8).fill_null("").alias("std_state"),
        pl.col("zip").fill_null("").str.strip_chars().str.slice(0, 5).alias("zip5"),
    )

    # Track standardisation changes on active rows
    df = df.with_columns(
        (
            (pl.col("std_address_line_1") != pl.col("address_line_1").fill_null(""))
            | (pl.col("std_first_name") != pl.col("first_name").fill_null(""))
            | (pl.col("std_state") != pl.col("state").fill_null(""))
        ).alias("_std_changed")
    )

    if address_ref_df.height == 0:
        df = df.with_columns(
            pl.lit(None).cast(pl.Utf8).alias("zip4"),
            pl.lit("not_deliverable").alias("dpv_status"),
        )
    else:
        ref = address_ref_df.select(
            ["std_address_line_1", "std_city", "std_state", "zip5", "zip4", "is_multi_unit"]
        ).unique(subset=["std_address_line_1", "std_city", "std_state", "zip5"])
        df = df.join(ref, on=["std_address_line_1", "std_city", "std_state", "zip5"], how="left")

        # CASS Enrichment: if zip5 was missing, match on (address, city, state) to fill zip5 + zip4
        ref_no_zip = (
            ref.unique(subset=["std_address_line_1", "std_city", "std_state"])
            .rename({"zip5": "_ref_zip5", "zip4": "_ref_zip4", "is_multi_unit": "_ref_multi"})
        )
        df = df.join(ref_no_zip, on=["std_address_line_1", "std_city", "std_state"], how="left")
        enrich_from_addr = pl.col("zip4").is_null() & (pl.col("zip5") == "") & pl.col("_ref_zip5").is_not_null()
        df = df.with_columns(
            pl.when(enrich_from_addr).then(pl.col("_ref_zip5")).otherwise(pl.col("zip5")).alias("zip5"),
            pl.when(enrich_from_addr).then(pl.col("_ref_zip4")).otherwise(pl.col("zip4")).alias("zip4"),
            pl.when(enrich_from_addr).then(pl.col("_ref_multi")).otherwise(pl.col("is_multi_unit")).alias("is_multi_unit"),
            (pl.col("_std_changed") | enrich_from_addr).alias("_std_changed"),
        ).drop(["_ref_zip5", "_ref_zip4", "_ref_multi"])

        # CASS Enrichment: if city or state was missing, match on (address, zip5) to fill city + state + zip4
        ref_by_zip = (
            ref.unique(subset=["std_address_line_1", "zip5"])
            .rename({"std_city": "_ref_city", "std_state": "_ref_state", "zip4": "_ref_zip4_b", "is_multi_unit": "_ref_multi_b"})
        )
        df = df.join(ref_by_zip, on=["std_address_line_1", "zip5"], how="left")
        enrich_from_zip = (
            pl.col("zip4").is_null()
            & ((pl.col("std_city") == "") | (pl.col("std_state") == ""))
            & pl.col("_ref_zip4_b").is_not_null()
        )
        df = df.with_columns(
            pl.when(enrich_from_zip).then(pl.col("_ref_city")).otherwise(pl.col("std_city")).alias("std_city"),
            pl.when(enrich_from_zip).then(pl.col("_ref_state")).otherwise(pl.col("std_state")).alias("std_state"),
            pl.when(enrich_from_zip).then(pl.col("_ref_zip4_b")).otherwise(pl.col("zip4")).alias("zip4"),
            pl.when(enrich_from_zip).then(pl.col("_ref_multi_b")).otherwise(pl.col("is_multi_unit")).alias("is_multi_unit"),
            (pl.col("_std_changed") | enrich_from_zip).alias("_std_changed"),
        ).drop(["_ref_city", "_ref_state", "_ref_zip4_b", "_ref_multi_b"])

        df = df.with_columns(
            pl.when(pl.col("zip4").is_null() | (pl.col("zip5") == ""))
            .then(pl.lit("not_deliverable"))
            .when(
                pl.col("is_multi_unit").fill_null(False)
                & (pl.col("std_address_line_2") == "")
                & (~pl.col("std_address_line_1").str.contains(r"\b(APT|STE|UNIT|FL|BLDG)\b"))
            )
            .then(pl.lit("missing_unit"))
            .otherwise(pl.lit("confirmed"))
            .alias("dpv_status")
        )

    cass_reason_expr = (
        pl.when(pl.col("_status") != "ACTIVE")
        .then(pl.lit(None))
        .when((pl.col("dpv_status") == "not_deliverable") & pl.lit(require_dpv_confirmed))
        .then(pl.lit("CASS_NOT_DELIVERABLE"))
        .when((pl.col("dpv_status") == "missing_unit") & pl.lit(reject_missing_unit))
        .then(pl.lit("CASS_MISSING_UNIT"))
        .otherwise(pl.lit(None))
    )

    df = df.with_columns(cass_reason_expr.alias("_cass_reason"))
    df = df.with_columns(
        pl.when(pl.col("_cass_reason").is_not_null())
        .then(pl.lit("REJECTED"))
        .otherwise(pl.col("_status"))
        .alias("_status"),
        pl.coalesce([pl.col("_reason_code"), pl.col("_cass_reason")]).alias("_reason_code"),
    )

    active_changed = df.filter((pl.col("_status") == "ACTIVE") & pl.col("_std_changed")).height
    cass_failed = df.filter(pl.col("_cass_reason").is_not_null())
    reason_counts = {
        row["_cass_reason"]: int(row["len"])
        for row in cass_failed.group_by("_cass_reason").len().iter_rows(named=True)
    }
    return df, reason_counts, active_changed


def step_ncoa(
    df: pl.DataFrame,
    movers_ref_df: pl.DataFrame,
    postal_cfg: dict[str, Any],
) -> tuple[pl.DataFrame, dict[str, int], int]:
    """Simulate NCOALink: replace moved addresses with current address and keep old address for audit."""
    move_window_months = int(postal_cfg.get("ncoa_move_window_months", 48))
    apply_family_moves = bool(postal_cfg.get("apply_family_moves", False))
    cutoff_date = date.today() - timedelta(days=move_window_months * 30)

    df = df.with_columns(pl.col("std_address_line_1").alias("old_address_line_1"))

    if movers_ref_df.height == 0:
        df = df.with_columns(pl.lit(False).alias("ncoa_updated"))
        return df, {}, 0

    movers = movers_ref_df.filter(pl.col("move_date") >= cutoff_date).unique(
        subset=["std_first_name", "std_last_name", "old_std_address", "old_zip5"]
    )

    df = df.join(
        movers.select(
            [
                "std_first_name",
                "std_last_name",
                pl.col("old_std_address").alias("std_address_line_1"),
                pl.col("old_zip5").alias("zip5"),
                "new_address_line_1",
                "new_city",
                "new_state",
                "new_zip5",
                "new_zip4",
            ]
        ),
        on=["std_first_name", "std_last_name", "std_address_line_1", "zip5"],
        how="left",
    )

    if apply_family_moves:
        fam_movers = movers_ref_df.filter(pl.col("move_date") >= cutoff_date).unique(
            subset=["std_last_name", "old_std_address", "old_zip5"]
        )
        df = df.join(
            fam_movers.select(
                [
                    "std_last_name",
                    pl.col("old_std_address").alias("std_address_line_1"),
                    pl.col("old_zip5").alias("zip5"),
                    pl.col("new_address_line_1").alias("_fam_addr"),
                    pl.col("new_city").alias("_fam_city"),
                    pl.col("new_state").alias("_fam_state"),
                    pl.col("new_zip5").alias("_fam_zip5"),
                    pl.col("new_zip4").alias("_fam_zip4"),
                ]
            ),
            on=["std_last_name", "std_address_line_1", "zip5"],
            how="left",
        )
        df = df.with_columns(
            pl.coalesce([pl.col("new_address_line_1"), pl.col("_fam_addr")]).alias("new_address_line_1"),
            pl.coalesce([pl.col("new_city"), pl.col("_fam_city")]).alias("new_city"),
            pl.coalesce([pl.col("new_state"), pl.col("_fam_state")]).alias("new_state"),
            pl.coalesce([pl.col("new_zip5"), pl.col("_fam_zip5")]).alias("new_zip5"),
            pl.coalesce([pl.col("new_zip4"), pl.col("_fam_zip4")]).alias("new_zip4"),
        ).drop(["_fam_addr", "_fam_city", "_fam_state", "_fam_zip5", "_fam_zip4"])

    moved_mask = (pl.col("_status") == "ACTIVE") & pl.col("new_address_line_1").is_not_null()
    df = df.with_columns(
        moved_mask.alias("ncoa_updated"),
        pl.when(moved_mask).then(pl.col("new_address_line_1")).otherwise(pl.col("std_address_line_1")).alias("std_address_line_1"),
        pl.when(moved_mask).then(pl.col("new_city")).otherwise(pl.col("std_city")).alias("std_city"),
        pl.when(moved_mask).then(pl.col("new_state")).otherwise(pl.col("std_state")).alias("std_state"),
        pl.when(moved_mask).then(pl.col("new_zip5")).otherwise(pl.col("zip5")).alias("zip5"),
        pl.when(moved_mask).then(pl.col("new_zip4")).otherwise(pl.col("zip4")).alias("zip4"),
    ).drop(["new_address_line_1", "new_city", "new_state", "new_zip5", "new_zip4"])

    moved_count = df.filter(pl.col("ncoa_updated")).height
    reason_counts = {"NCOA_MOVED": moved_count} if moved_count > 0 else {}
    return df, reason_counts, moved_count


def _build_match_key_expr(preset: str) -> pl.Expr:
    """Build Polars match-key expression for strict, standard, or relaxed deduplication."""
    if preset == "standard":
        return pl.concat_str(
            [
                pl.col("std_last_name"),
                pl.col("std_first_name"),
                pl.col("std_address_line_1"),
                pl.col("zip5"),
            ],
            separator="|",
        )
    if preset == "relaxed":
        return pl.concat_str(
            [
                pl.col("std_last_name"),
                pl.col("std_first_name").str.slice(0, 1),
                pl.col("std_address_line_1"),
                pl.col("zip5"),
            ],
            separator="|",
        )
    return pl.concat_str(
        [
            pl.col("std_last_name"),
            pl.col("std_first_name"),
            pl.col("std_address_line_1"),
            pl.col("zip5"),
            pl.col("zip4").fill_null("0000"),
        ],
        separator="|",
    )


def step_deduplicate(
    df: pl.DataFrame,
    prior_campaign_keys: set[str] | None = None,
    level: str = "individual",
    match_key_preset: str = "strict",
    survivorship: str = "most_recent_then_most_complete",
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Deduplicate active records (configurable match key + survivorship + optional household merge)."""
    prior_keys = prior_campaign_keys or set()

    cols = set(df.columns)
    completeness_terms: list[pl.Expr] = [pl.lit(0)]
    if "dob" in cols:
        completeness_terms.append(
            pl.when(pl.col("dob").is_not_null() & (pl.col("dob").cast(pl.Utf8).str.len_chars() > 0)).then(1).otherwise(0)
        )
    if "zip4" in cols:
        completeness_terms.append(
            pl.when(pl.col("zip4").is_not_null() & (pl.col("zip4").cast(pl.Utf8).str.len_chars() > 0)).then(1).otherwise(0)
        )
    if "external_customer_id" in cols:
        completeness_terms.append(
            pl.when(
                pl.col("external_customer_id").is_not_null()
                & (pl.col("external_customer_id").cast(pl.Utf8).str.len_chars() > 0)
            )
            .then(1)
            .otherwise(0)
        )
    if "dpv_status" in cols:
        completeness_terms.append(pl.when(pl.col("dpv_status") == "confirmed").then(1).otherwise(0))

    completeness_expr = completeness_terms[0]
    for term in completeness_terms[1:]:
        completeness_expr = completeness_expr + term

    propensity_terms: list[pl.Expr] = [pl.lit(0)]
    if "dpv_status" in cols:
        propensity_terms.append(pl.when(pl.col("dpv_status") == "confirmed").then(40).otherwise(0))
    if "age" in cols:
        propensity_terms.append(
            pl.when(pl.col("age").cast(pl.Int64, strict=False).is_between(28, 65).fill_null(False))
            .then(30)
            .otherwise(10)
        )
    if "ncoa_updated" in cols:
        propensity_terms.append(pl.when(~pl.col("ncoa_updated").fill_null(False)).then(20).otherwise(0))

    propensity_hint_expr = propensity_terms[0]
    for term in propensity_terms[1:]:
        propensity_hint_expr = propensity_hint_expr + term

    df = df.with_columns(
        _build_match_key_expr(match_key_preset).alias("_match_key"),
        pl.concat_str(
            [
                pl.col("std_address_line_1"),
                pl.col("zip5"),
            ],
            separator="|",
        ).alias("_household_key"),
        pl.col("partner_record_date").fill_null("1900-01-01").alias("_sort_date"),
        completeness_expr.alias("_completeness"),
        propensity_hint_expr.alias("_score_hint"),
    )

    if survivorship == "most_complete":
        sort_cols = ["_completeness", "_sort_date", "source_row_id"]
        sort_desc = [True, True, False]
    elif survivorship == "highest_propensity":
        sort_cols = ["_score_hint", "_sort_date", "source_row_id"]
        sort_desc = [True, True, False]
    else:
        sort_cols = ["_sort_date", "_completeness", "source_row_id"]
        sort_desc = [True, True, False]

    active = df.filter(pl.col("_status") == "ACTIVE").sort(
        ["_match_key", *sort_cols],
        descending=[False, *sort_desc],
    )
    active = active.with_columns(
        (
            pl.col("_match_key").is_duplicated()
            & (pl.col("_match_key").cum_count().over("_match_key") > 1)
        ).alias("_intra_dup"),
        pl.col("_match_key").is_in(list(prior_keys)).alias("_cross_dup"),
    )
    dup_ids = set(
        active.filter(pl.col("_intra_dup") | pl.col("_cross_dup"))["source_row_id"].to_list()
    )

    hh_dup_ids: set[int] = set()
    if level == "household":
        surviving_after_ind = active.filter(~pl.col("source_row_id").is_in(list(dup_ids))).sort(
            ["_household_key", *sort_cols],
            descending=[False, *sort_desc],
        )
        surviving_after_ind = surviving_after_ind.with_columns(
            (
                pl.col("_household_key").is_duplicated()
                & (pl.col("_household_key").cum_count().over("_household_key") > 1)
            ).alias("_hh_dup")
        )
        hh_dup_ids = set(
            surviving_after_ind.filter(pl.col("_hh_dup"))["source_row_id"].to_list()
        )

    df = df.with_columns(
        pl.when(
            (pl.col("_status") == "ACTIVE")
            & (pl.col("source_row_id").is_in(list(dup_ids)) | pl.col("source_row_id").is_in(list(hh_dup_ids)))
        )
        .then(pl.lit("DUPLICATE"))
        .otherwise(pl.col("_status"))
        .alias("_status"),
        pl.when((pl.col("_status") == "ACTIVE") & pl.col("source_row_id").is_in(list(dup_ids)))
        .then(pl.lit("DEDUPE_DUPLICATE"))
        .when((pl.col("_status") == "ACTIVE") & pl.col("source_row_id").is_in(list(hh_dup_ids)))
        .then(pl.lit("DEDUPE_HOUSEHOLD_MERGED"))
        .otherwise(pl.col("_reason_code"))
        .alias("_reason_code"),
    )
    reasons: dict[str, int] = {}
    if dup_ids:
        reasons["DEDUPE_DUPLICATE"] = len(dup_ids)
    if hh_dup_ids:
        reasons["DEDUPE_HOUSEHOLD_MERGED"] = len(hh_dup_ids)
    return df, reasons


def step_suppress(
    df: pl.DataFrame,
    suppression_map: dict[str, str],
    excluded_states: set[str],
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Apply active suppression lists and regulatory state/product exclusions."""
    df = df.with_columns(
        pl.concat_str(
            [
                pl.col("std_first_name"),
                pl.col("std_last_name"),
                pl.col("std_address_line_1"),
                pl.col("zip5"),
            ],
            separator="|",
        ).alias("_supp_key")
    )

    def _lookup_supp(k: str | None) -> str | None:
        if k is None:
            return None
        return suppression_map.get(k)

    df = df.with_columns(
        pl.col("_supp_key").map_elements(_lookup_supp, return_dtype=pl.Utf8).alias("_supp_list_reason")
    )

    supp_reason_expr = (
        pl.when(pl.col("_status") != "ACTIVE")
        .then(pl.lit(None))
        .when(pl.col("_supp_list_reason").is_not_null())
        .then(pl.col("_supp_list_reason"))
        .when(pl.col("std_state").is_in(list(excluded_states)))
        .then(pl.lit("SUPP_REGULATORY_STATE_EXCLUSION"))
        .otherwise(pl.lit(None))
    )

    df = df.with_columns(supp_reason_expr.alias("_supp_reason"))
    df = df.with_columns(
        pl.when(pl.col("_supp_reason").is_not_null())
        .then(pl.lit("SUPPRESSED"))
        .otherwise(pl.col("_status"))
        .alias("_status"),
        pl.coalesce([pl.col("_reason_code"), pl.col("_supp_reason")]).alias("_reason_code"),
    )

    suppressed = df.filter(pl.col("_supp_reason").is_not_null())
    reason_counts = {
        row["_supp_reason"]: int(row["len"])
        for row in suppressed.group_by("_supp_reason").len().iter_rows(named=True)
    }
    return df, reason_counts


def step_score_and_select(
    df: pl.DataFrame,
    selection_cfg: dict[str, Any],
    campaign_code: str,
    partner_code: str,
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Compute propensity score, deciles (1-10), key codes, and apply mail quantity cap."""
    weights = selection_cfg.get("scoring_weights", {})
    w_dpv = float(weights.get("dpv_confirmed", 40))
    w_age = float(weights.get("age_prime", 30))
    w_ncoa = float(weights.get("ncoa_stable", 20))
    w_base = float(weights.get("base", 10))
    min_propensity = float(selection_cfg.get("min_propensity_score", 0) or 0)
    selection_method = str(selection_cfg.get("selection_method", "HIGHEST_PROPENSITY")).upper()
    max_qty = selection_cfg.get("max_mail_quantity")

    df = df.with_columns(
        (
            pl.lit(w_base)
            + pl.when(pl.col("dpv_status") == "confirmed").then(w_dpv).otherwise(0.0)
            + pl.when((pl.col("_effective_age") >= 30) & (pl.col("_effective_age") <= 65)).then(w_age).otherwise(10.0)
            + pl.when(~pl.col("ncoa_updated")).then(w_ncoa).otherwise(5.0)
        ).alias("propensity_score"),
        pl.when(pl.col("_effective_age") < 35)
        .then(pl.lit("SEG_18_34"))
        .when(pl.col("_effective_age") < 55)
        .then(pl.lit("SEG_35_54"))
        .otherwise(pl.lit("SEG_55_PLUS"))
        .alias("_segment_code"),
    )
    df = df.with_columns(
        pl.concat_str(
            [pl.lit(campaign_code), pl.lit(partner_code), pl.col("_segment_code")],
            separator="-",
        ).alias("key_code"),
        ((pl.col("propensity_score") / 10.0).ceil().clip(1, 10).cast(pl.Int32)).alias("decile"),
    )

    sel_reasons: dict[str, int] = {}
    if min_propensity > 0:
        low_mask = (pl.col("_status") == "ACTIVE") & (pl.col("propensity_score") < min_propensity)
        low_cnt = df.filter(low_mask).height
        if low_cnt > 0:
            sel_reasons["SEL_LOW_PROPENSITY"] = low_cnt
            df = df.with_columns(
                pl.when(low_mask).then(pl.lit("LOW_PROPENSITY")).otherwise(pl.col("_status")).alias("_status"),
                pl.when(low_mask).then(pl.lit("SEL_LOW_PROPENSITY")).otherwise(pl.col("_reason_code")).alias("_reason_code"),
            )

    holdout_pct = float(selection_cfg.get("holdout_pct", 0) or 0)
    if holdout_pct > 0:
        active_ids = df.filter(pl.col("_status") == "ACTIVE").sort("source_row_id")["source_row_id"].to_list()
        holdout_cnt = int(round(len(active_ids) * (holdout_pct / 100.0)))
        if holdout_cnt > 0 and active_ids:
            stride = max(1, len(active_ids) // holdout_cnt)
            holdout_ids = set(active_ids[::stride][:holdout_cnt])
            ho_mask = (pl.col("_status") == "ACTIVE") & pl.col("source_row_id").is_in(list(holdout_ids))
            actual_ho = df.filter(ho_mask).height
            if actual_ho > 0:
                sel_reasons["SEL_CONTROL_HOLDOUT"] = actual_ho
                df = df.with_columns(
                    pl.when(ho_mask).then(pl.lit("CONTROL_HOLDOUT")).otherwise(pl.col("_status")).alias("_status"),
                    pl.when(ho_mask).then(pl.lit("SEL_CONTROL_HOLDOUT")).otherwise(pl.col("_reason_code")).alias("_reason_code"),
                )

    if max_qty is not None:
        active_df = df.filter(pl.col("_status") == "ACTIVE")
        if selection_method == "HIGHEST_PROPENSITY":
            ordered = active_df.sort(["propensity_score", "source_row_id"], descending=[True, False])
            keep_ids = set(ordered.head(int(max_qty))["source_row_id"].to_list())
        elif selection_method == "NTH_RECORD" and active_df.height > int(max_qty) and int(max_qty) > 0:
            step = max(1, active_df.height // int(max_qty))
            ids_all = active_df.sort("source_row_id")["source_row_id"].to_list()
            keep_ids = set(ids_all[::step][: int(max_qty)])
        else:
            keep_ids = set(active_df.sort("source_row_id").head(int(max_qty))["source_row_id"].to_list())

        over_cap_mask = (pl.col("_status") == "ACTIVE") & (~pl.col("source_row_id").is_in(list(keep_ids)))
        over_cap_count = df.filter(over_cap_mask).height
        if over_cap_count > 0:
            sel_reasons["SEL_OVER_CAP"] = over_cap_count
            df = df.with_columns(
                pl.when(over_cap_mask).then(pl.lit("OVER_CAP")).otherwise(pl.col("_status")).alias("_status"),
                pl.when(over_cap_mask).then(pl.lit("SEL_OVER_CAP")).otherwise(pl.col("_reason_code")).alias("_reason_code"),
            )

    df = df.with_columns(
        pl.when(pl.col("_status") == "ACTIVE")
        .then(pl.lit("MAILABLE"))
        .otherwise(pl.col("_status"))
        .alias("final_status")
    )
    return df, sel_reasons


def evaluate_step_tolerance(
    step_name: str,
    in_count: int,
    rejected_count: int,
    reason_counts: dict[str, int],
    tolerances: list[Any],
) -> tuple[str, str | None]:
    """Evaluate configured warn_pct and stop_pct tolerances for a step."""
    if in_count <= 0:
        return "OK", None

    worst_status = "OK"
    details: list[str] = []

    for tol in tolerances:
        if tol.step_name != step_name:
            continue
        if tol.metric_name in {"rejected_pct", "duplicate_pct", "suppressed_pct"}:
            count = rejected_count
        elif tol.metric_name == "not_deliverable_pct":
            count = reason_counts.get("CASS_NOT_DELIVERABLE", 0)
        elif tol.metric_name == "missing_unit_pct":
            count = reason_counts.get("CASS_MISSING_UNIT", 0)
        elif tol.metric_name == "ncoa_moved_pct":
            count = reason_counts.get("NCOA_MOVED", 0)
        else:
            count = rejected_count

        rate = (count / in_count) * 100.0
        if rate >= tol.stop_pct:
            worst_status = "STOP"
            details.append(f"{tol.metric_name}={rate:.2f}% >= stop_pct({tol.stop_pct}%)")
        elif rate >= tol.warn_pct and worst_status != "STOP":
            worst_status = "WARNING"
            details.append(f"{tol.metric_name}={rate:.2f}% >= warn_pct({tol.warn_pct}%)")

    return worst_status, ("; ".join(details) if details else None)
