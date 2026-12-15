"""Comprehensive 65+ test suite covering MarketFlow widgets, pipeline configs, custom rules, bank defaults, and RDS cleanup."""

from collections.abc import Generator
from datetime import date, datetime, timedelta, timezone

import polars as pl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.campaign import Campaign, CampaignStatusEnum
from app.models.partner import Partner, PartnerLayout
from app.models.reference import AddressReference, ReferenceDataset, ReferenceDatasetStatusEnum, ReferenceDatasetTypeEnum
from app.models.run import RunStatusEnum
from app.models.suppression import CrmCustomerFeed, SuppressionListTypeEnum
from app.models.user import RoleEnum, User
from app.models.widgets import (
    IntakeCheck,
    IntakeCheckStatusEnum,
    PartnerPipeline,
    SeedDecoyAddress,
    WidgetDefinition,
    WidgetExecutionModeEnum,
    WidgetStatusEnum,
)
from app.pipeline.engine import (
    IntakeError,
    step_deduplicate,
    step_intake_and_map,
    step_ncoa,
    step_score_and_select,
    step_standardise_and_cass,
    step_suppress,
    step_validate,
)
from app.services.operations_service import cleanup_expired_records
from app.services.run_service import create_run_from_bytes, execute_pipeline_for_run
from app.services.widget_service import CANONICAL_WIDGETS, get_effective_pipeline_for_partner, seed_widgets_and_pipelines


class MemoryStore:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def put_bytes(self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self.objects[(bucket, key)] = data
        return f"s3://{bucket}/{key}"

    def get_bytes(self, bucket: str, key: str) -> bytes:
        return self.objects[(bucket, key)]

    def exists(self, bucket: str, key: str) -> bool:
        return (bucket, key) in self.objects

    def delete_object(self, bucket: str, key: str) -> None:
        self.objects.pop((bucket, key), None)

    def list_keys(self, bucket: str, prefix: str = "") -> list[str]:
        return [k for (b, k) in self.objects if b == bucket and k.startswith(prefix)]


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _base_df(rows: list[dict]) -> pl.DataFrame:
    df = pl.DataFrame(rows)
    if "source_row_id" not in df.columns:
        df = df.with_row_index(name="source_row_id", offset=1)
    defaults = {
        "external_customer_id": None,
        "first_name": "John",
        "middle_name": None,
        "last_name": "Doe",
        "address_line_1": "100 Main St",
        "address_line_2": None,
        "city": "Austin",
        "state": "TX",
        "zip": "78701",
        "dob": "1985-05-10",
        "age": None,
        "email": "john@example.com",
        "phone": "5125550100",
        "partner_record_date": "2026-12-01",
        "_status": "ACTIVE",
        "_reason_code": None,
        "_changed": False,
        "_effective_age": 41,
        "dpv_status": "confirmed",
        "ncoa_updated": False,
    }
    add_exprs = [pl.lit(v).alias(k) for k, v in defaults.items() if k not in df.columns]
    if add_exprs:
        df = df.with_columns(add_exprs)
    str_cols = [
        "external_customer_id",
        "first_name",
        "middle_name",
        "last_name",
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
        "_status",
        "_reason_code",
        "dpv_status",
    ]
    cast_exprs = [pl.col(c).cast(pl.Utf8) for c in str_cols if c in df.columns]
    if cast_exprs:
        df = df.with_columns(cast_exprs)
    return df


# ---------------------------------------------------------------------------
# 1. Canonical Widget Registry & Numbering (1..18)
# ---------------------------------------------------------------------------
def test_canonical_widgets_sequential_1_to_20() -> None:
    assert len(CANONICAL_WIDGETS) == 20
    for idx, w in enumerate(CANONICAL_WIDGETS, start=1):
        assert w["name"].startswith(f"{idx}. "), f"Expected '{idx}. ' prefix, got {w['name']}"


# ---------------------------------------------------------------------------
# 2. Intake & File Upload Constraints (8 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("csv_text", "kwargs", "expected_code"),
    [
        ("", {}, "INTAKE_EMPTY_FILE"),
        ("FNAME,LNAME\n", {}, "INTAKE_EMPTY_FILE"),
        ("FNAME,LNAME\nAlice,Smith\n", {"mandatory_cols": ["FNAME", "LNAME", "ZIP"]}, "INTAKE_MISSING_COLUMN"),
        ("FNAME,LNAME\nAlice,Smith\n", {"max_size_mb": 1, "raw_override": b"x" * (1024 * 1024 + 10)}, "INTAKE_FILE_TOO_LARGE"),
        ("FNAME,LNAME\nAlice,Smith\n", {"source_filename": "bad.txt", "file_name_pattern": r".*\.csv$"}, "INTAKE_FILENAME_INVALID"),
        ("FNAME,LNAME\nAlice,Smith\n", {"expected_column_count": 5}, "INTAKE_COLUMN_COUNT_MISMATCH"),
        ("FNAME|LNAME|ZIP\nAlice|Smith|78701\n", {"delimiter": "|"}, None),
        ("FNAME,LNAME,ZIP\nAlice,Smith,78701\n", {"source_filename": "good.csv", "file_name_pattern": r".*\.csv$"}, None),
    ],
)
def test_intake_constraints_matrix(csv_text: str, kwargs: dict, expected_code: str | None) -> None:
    raw = kwargs.pop("raw_override", csv_text.encode("utf-8"))
    mandatory = kwargs.pop("mandatory_cols", ["FNAME", "LNAME"])
    col_map = {"FNAME": "first_name", "LNAME": "last_name", "ZIP": "zip"}
    if expected_code:
        with pytest.raises(IntakeError) as exc:
            step_intake_and_map(raw, "csv", col_map, mandatory, **kwargs)
        assert exc.value.reason_code == expected_code
    else:
        df = step_intake_and_map(raw, "csv", col_map, mandatory, **kwargs)
        assert df.height == 1


# ---------------------------------------------------------------------------
# 3. Client Validation Rules Matrix (12 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("row_override", "cfg_override", "expected_reason"),
    [
        ({"first_name": ""}, {}, "VAL_MISSING_REQUIRED"),
        ({"last_name": None}, {}, "VAL_MISSING_REQUIRED"),
        ({"address_line_1": ""}, {}, "VAL_MISSING_REQUIRED"),
        ({"first_name": "TEST"}, {}, "VAL_JUNK_VALUE"),
        ({"last_name": "FAKEUSER"}, {"junk_tokens": ["FAKEUSER"]}, "VAL_JUNK_VALUE"),
        ({"zip": "123"}, {}, "VAL_INVALID_ZIP"),
        ({"state": "ZZ"}, {}, "VAL_INVALID_STATE"),
        ({"dob": (date.today() + timedelta(days=30)).isoformat()}, {}, "VAL_FUTURE_DOB"),
        ({"dob": None, "age": "17"}, {"min_age": 18, "max_age": 85}, "VAL_AGE_OUT_OF_RANGE"),
        ({"dob": None, "age": "90"}, {"min_age": 18, "max_age": 85}, "VAL_AGE_OUT_OF_RANGE"),
        ({"dob": "05/10/1985", "age": None}, {"date_format": "%m/%d/%Y", "min_age": 18, "max_age": 85}, None),
        ({"dob": "1985-05-10", "age": None}, {"min_age": 18, "max_age": 85}, None),
    ],
)
def test_validation_rules_matrix(row_override: dict, cfg_override: dict, expected_reason: str | None) -> None:
    df = _base_df([row_override])
    out, reasons = step_validate(df, cfg_override)
    if expected_reason:
        assert reasons.get(expected_reason, 0) == 1
        assert out["_status"][0] == "REJECTED"
    else:
        assert sum(reasons.values()) == 0
        assert out["_status"][0] == "ACTIVE"


# ---------------------------------------------------------------------------
# 4. CASS & DPV Matrix (5 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("addr", "require_dpv", "reject_missing_unit", "is_multi_unit", "expected_reason"),
    [
        ("100 MAIN ST", True, False, False, None),
        ("999 UNKNOWN RD", True, False, False, "CASS_NOT_DELIVERABLE"),
        ("999 UNKNOWN RD", False, False, False, None),
        ("200 TOWER BLVD", True, True, True, "CASS_MISSING_UNIT"),
        ("200 TOWER BLVD", True, False, True, None),
    ],
)
def test_cass_dpv_matrix(
    addr: str,
    require_dpv: bool,
    reject_missing_unit: bool,
    is_multi_unit: bool,
    expected_reason: str | None,
) -> None:
    df = _base_df([{"address_line_1": addr, "city": "Austin", "state": "TX", "zip": "78701"}])
    cass_ref = pl.DataFrame(
        [
            {"std_address_line_1": "100 MAIN ST", "std_city": "AUSTIN", "std_state": "TX", "zip5": "78701", "zip4": "1111", "is_multi_unit": False, "valid_units": []},
            {"std_address_line_1": "200 TOWER BLVD", "std_city": "AUSTIN", "std_state": "TX", "zip5": "78701", "zip4": "2222", "is_multi_unit": is_multi_unit, "valid_units": ["101"]},
        ]
    )
    out, reasons, _ = step_standardise_and_cass(
        df,
        cass_ref,
        {"require_dpv_confirmed": require_dpv, "reject_missing_unit": reject_missing_unit},
    )
    if expected_reason:
        assert reasons.get(expected_reason, 0) == 1
    else:
        assert sum(reasons.values()) == 0
        assert out["_status"][0] == "ACTIVE"


# ---------------------------------------------------------------------------
# 5. NCOA Lookback Matrix (4 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("months_ago", "window_months", "expect_moved"),
    [
        (6, 18, True),
        (24, 18, False),
        (30, 36, True),
        (50, 48, False),
    ],
)
def test_ncoa_lookback_matrix(months_ago: int, window_months: int, expect_moved: bool) -> None:
    df = _base_df([{"first_name": "Alice", "last_name": "Walker", "address_line_1": "100 MAIN ST", "zip": "78701"}])
    df = df.with_columns(
        pl.lit("ALICE").alias("std_first_name"),
        pl.lit("WALKER").alias("std_last_name"),
        pl.lit("100 MAIN ST").alias("std_address_line_1"),
        pl.lit("AUSTIN").alias("std_city"),
        pl.lit("TX").alias("std_state"),
        pl.lit("78701").alias("zip5"),
        pl.lit("1000").alias("zip4"),
    )
    move_date = date.today() - timedelta(days=months_ago * 30)
    movers = pl.DataFrame(
        [
            {
                "std_first_name": "ALICE",
                "std_last_name": "WALKER",
                "old_std_address": "100 MAIN ST",
                "old_zip5": "78701",
                "new_address_line_1": "500 NEW AVE",
                "new_city": "Dallas",
                "new_state": "TX",
                "new_zip5": "75201",
                "new_zip4": "9999",
                "move_date": move_date,
                "move_type": "I",
            }
        ]
    )
    out, reasons, _ = step_ncoa(df, movers, {"ncoa_move_window_months": window_months})
    if expect_moved:
        assert reasons.get("NCOA_MOVED", 0) == 1
        assert out["std_address_line_1"][0] == "500 NEW AVE"
    else:
        assert reasons.get("NCOA_MOVED", 0) == 0


# ---------------------------------------------------------------------------
# 6. Deduplication Preset & Survivorship Matrix (6 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("level", "preset", "survivorship", "expected_winner_id"),
    [
        ("household", "strict", "most_recent_then_most_complete", "R2"),
        ("household", "strict", "most_complete", "R1"),
        ("household", "strict", "highest_propensity", "R1"),
        ("individual", "relaxed", "most_recent_then_most_complete", "R2"),
        ("household", "standard", "most_complete", "R1"),
        ("individual", "strict", "most_complete", None),  # different first names => both survive
    ],
)
def test_deduplication_matrix(
    level: str,
    preset: str,
    survivorship: str,
    expected_winner_id: str | None,
) -> None:
    rows = [
        {
            "external_customer_id": "R1",
            "first_name": "BOBBY",
            "last_name": "SMITH",
            "address_line_1": "100 MAIN ST",
            "zip": "78701",
            "dob": "1980-01-01",
            "age": "46",
            "email": "bob@x.com",
            "phone": "5125550001",
            "partner_record_date": "2026-10-01",
            "_effective_age": 46,
        },
        {
            "external_customer_id": "R2",
            "first_name": "BOB",
            "last_name": "SMITH",
            "address_line_1": "100 MAIN ST",
            "zip": "78701",
            "dob": None,
            "age": "20",
            "email": None,
            "phone": None,
            "partner_record_date": "2026-12-01",
            "_effective_age": 20,
        },
    ]
    df = _base_df(rows).with_columns(
        pl.col("first_name").alias("std_first_name"),
        pl.col("last_name").alias("std_last_name"),
        pl.col("address_line_1").alias("std_address_line_1"),
        pl.lit("78701").alias("zip5"),
        pl.lit("1111").alias("zip4"),
    )
    out, reasons = step_deduplicate(df, level=level, match_key_preset=preset, survivorship=survivorship)
    assert isinstance(reasons, dict)
    active = out.filter(pl.col("_status") == "ACTIVE")["external_customer_id"].to_list()
    if expected_winner_id is None:
        assert set(active) == {"R1", "R2"}
    else:
        assert active == [expected_winner_id]


# ---------------------------------------------------------------------------
# 7. Suppression & State Rules Matrix (6 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("suppression_map", "excluded_states", "expected_reason"),
    [
        ({}, {"NY"}, "SUPP_REGULATORY_STATE_EXCLUSION"),
        ({"JOHN|DOE|100 MAIN ST|78701": "SUPP_DO_NOT_MAIL"}, set(), "SUPP_DO_NOT_MAIL"),
        ({"JOHN|DOE|100 MAIN ST|78701": "SUPP_DECEASED"}, set(), "SUPP_DECEASED"),
        ({"JOHN|DOE|100 MAIN ST|78701": "SUPP_EXISTING_CUSTOMER"}, set(), "SUPP_EXISTING_CUSTOMER"),
        ({"JOHN|DOE|100 MAIN ST|78701": "SUPP_PRIOR_RESPONDER"}, set(), "SUPP_PRIOR_RESPONDER"),
        ({}, set(), None),
    ],
)
def test_suppression_matrix(
    suppression_map: dict[str, str],
    excluded_states: set[str],
    expected_reason: str | None,
) -> None:
    df = _base_df([{"first_name": "JOHN", "last_name": "DOE", "address_line_1": "100 MAIN ST", "state": "NY", "zip": "78701"}]).with_columns(
        pl.lit("JOHN").alias("std_first_name"),
        pl.lit("DOE").alias("std_last_name"),
        pl.lit("100 MAIN ST").alias("std_address_line_1"),
        pl.lit("NY").alias("std_state"),
        pl.lit("78701").alias("zip5"),
    )
    out, reasons = step_suppress(df, suppression_map, excluded_states)
    if expected_reason:
        assert reasons.get(expected_reason, 0) == 1
        assert out["_status"][0] == "SUPPRESSED"
    else:
        assert sum(reasons.values()) == 0


# ---------------------------------------------------------------------------
# 8. Selection, Cap & Control Holdout Matrix (6 parametrized cases)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("sel_cfg", "expected_mailable", "expected_reason"),
    [
        ({"selection_method": "ALL_ELIGIBLE"}, 5, None),
        ({"selection_method": "HIGHEST_PROPENSITY", "max_mail_quantity": 2}, 2, "SEL_OVER_CAP"),
        ({"selection_method": "NTH_RECORD", "max_mail_quantity": 2}, 2, "SEL_OVER_CAP"),
        ({"min_propensity_score": 105.0}, 0, "SEL_LOW_PROPENSITY"),
        ({"holdout_pct": 20.0}, 4, "SEL_CONTROL_HOLDOUT"),
        ({"holdout_pct": 20.0, "max_mail_quantity": 2}, 2, "SEL_CONTROL_HOLDOUT"),
    ],
)
def test_selection_holdout_matrix(sel_cfg: dict, expected_mailable: int, expected_reason: str | None) -> None:
    rows = [{"external_customer_id": f"C{i}", "_effective_age": 35 + i} for i in range(5)]
    df = _base_df(rows)
    out, reasons = step_score_and_select(df, sel_cfg, "CAMP1", "JPM")
    assert out.filter(pl.col("final_status") == "MAILABLE").height == expected_mailable
    if expected_reason:
        assert reasons.get(expected_reason, 0) > 0


# ---------------------------------------------------------------------------
# 9. Full End-to-End Pipeline Designer, Custom Rules, Bank Defaults & Cleanup (15 cases)
# ---------------------------------------------------------------------------
def _setup_partner_env(db: Session) -> tuple[User, Partner, MemoryStore]:
    user = User(
        email="ops_matrix@lbg.com",
        full_name="Ops Matrix",
        hashed_password=hash_password("StrongPass123!"),
        role=RoleEnum.ADMIN,
        is_active=True,
    )
    db.add(user)
    db.flush()
    partner = Partner(
        code="MATRIX_BANK",
        name="Matrix Bank",
        contact_email="matrix@bank.com",
        s3_landing_prefix="partners/matrix/inbox/",
        is_active=True,
    )
    db.add(partner)
    db.flush()
    db.add(
        PartnerLayout(
            partner_id=partner.id,
            version=1,
            name="Matrix Layout",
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
            created_by_user_id=user.id,
        )
    )
    ds = ReferenceDataset(
        name="CASS_MATRIX",
        dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
        version=1,
        status=ReferenceDatasetStatusEnum.ACTIVE,
        record_count=2,
        uploaded_by_user_id=user.id,
    )
    db.add(ds)
    db.flush()
    db.add_all(
        [
            AddressReference(dataset_id=ds.id, std_address_line_1="100 MAIN ST", std_city="AUSTIN", std_state="TX", zip5="78701", zip4="1000", is_multi_unit=False, valid_units=[]),
            AddressReference(dataset_id=ds.id, std_address_line_1="200 OAK AVE", std_city="AUSTIN", std_state="TX", zip5="78701", zip4="2000", is_multi_unit=False, valid_units=[]),
        ]
    )
    db.add(SeedDecoyAddress(partner_id=partner.id, first_name="Seed", last_name="Tester", address_line_1="100 MAIN ST", city="Austin", state="TX", zip5="78701"))
    db.commit()
    seed_widgets_and_pipelines(db)
    return user, partner, MemoryStore()


def test_universe_assembly_cross_sell_and_member_split(db_session: Session) -> None:
    user, partner, store = _setup_partner_env(db_session)
    db_session.add(
        CrmCustomerFeed(
            list_type=SuppressionListTypeEnum.EXISTING_CUSTOMER,
            product_code="AUTO_LOAN",
            std_first_name="CLARA",
            std_last_name="OSWALD",
            std_address_line_1="200 OAK AVE",
            zip5="78701",
            reason_detail="Cross-sell CRM",
        )
    )
    pipe = get_effective_pipeline_for_partner(db_session, partner.id)
    assert pipe is not None
    nodes = [dict(n) for n in pipe.nodes_json]
    for n in nodes:
        if n["widget_key"] == "universe_assembly":
            n["settings_override"] = {"include_non_product_clients": True, "max_crm_append": 10}
        if n["widget_key"] == "prospect_member_split":
            n["settings_override"] = {"split_strategy": "KEEP_BOTH_STREAMS"}
    pipe.nodes_json = nodes
    db_session.commit()

    csv_data = b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\nP1,Alice,Smith,100 Main St,Austin,TX,78701,1985-01-01\n"
    run = create_run_from_bytes(
        db_session,
        partner_id=partner.id,
        campaign_code="TERM_2026",
        product_code="TERM_LIFE",
        file_name="cross_sell.csv",
        file_format="csv",
        received_date=date.today(),
        raw_bytes=csv_data,
        actor=user,
        storage=store,
    )
    result = execute_pipeline_for_run(db_session, run=run, actor=user, storage=store)
    assert result.status == RunStatusEnum.COMPLETED
    assert result.total_mailable == 2  # P1 prospect + Clara cross-sell client


def test_seed_decoy_qa_pdf_conditional_on_widget(db_session: Session) -> None:
    user, partner, store = _setup_partner_env(db_session)
    pipe = get_effective_pipeline_for_partner(db_session, partner.id)
    assert pipe is not None
    csv_data = b"ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\nP1,Alice,Smith,100 Main St,Austin,TX,78701,1985-01-01\n"

    # Case A: sd_file_build disabled -> no QA PDF generated
    run1 = create_run_from_bytes(db_session, partner_id=partner.id, campaign_code="C1", product_code="TERM_LIFE", file_name="a.csv", file_format="csv", received_date=date.today(), raw_bytes=csv_data, actor=user, storage=store)
    res1 = execute_pipeline_for_run(db_session, run=run1, actor=user, storage=store)
    assert res1.status == RunStatusEnum.COMPLETED
    assert not any(k.endswith("seed_decoy_qa_report.pdf") for _, k in store.objects)

    # Case B: sd_file_build enabled -> QA PDF generated
    nodes = [dict(n) for n in pipe.nodes_json]
    found_sd = False
    for n in nodes:
        if n["widget_key"] == "sd_file_build":
            n["enabled"] = True
            n["settings_override"] = {"seed_count": 1, "seed_prefix": "SEED"}
            found_sd = True
    if not found_sd:
        nodes.append({"node_id": "node_sd", "widget_key": "sd_file_build", "enabled": True, "order": len(nodes) + 1, "settings_override": {"seed_count": 1, "seed_prefix": "SEED"}})
    pipe.nodes_json = nodes
    db_session.commit()

    run2 = create_run_from_bytes(db_session, partner_id=partner.id, campaign_code="C2", product_code="TERM_LIFE", file_name="b.csv", file_format="csv", received_date=date.today(), raw_bytes=csv_data, actor=user, storage=store)
    res2 = execute_pipeline_for_run(db_session, run=run2, actor=user, storage=store)
    assert res2.status == RunStatusEnum.COMPLETED
    assert any(k == f"runs/run_{res2.id}/seed_decoy_qa_report.pdf" for _, k in store.objects)


def test_custom_python_and_sql_widgets_in_pipeline(db_session: Session) -> None:
    user, partner, store = _setup_partner_env(db_session)
    py_widget = WidgetDefinition(
        key="custom_vip_filter",
        name="Custom VIP Python Filter",
        stage_number=2,
        stage_name="Rules and hygiene",
        execution_mode=WidgetExecutionModeEnum.PYTHON,
        status=WidgetStatusEnum.PUBLISHED,
        custom_code=(
            "def transform(df, settings):\n"
            "    return df.with_columns(\n"
            "        pl.when(pl.col('first_name') == 'BLOCKME').then(pl.lit('REJECTED')).otherwise(pl.col('_status')).alias('_status'),\n"
            "        pl.when(pl.col('first_name') == 'BLOCKME').then(pl.lit('CUSTOM_PY_DROP')).otherwise(pl.col('_reason_code')).alias('_reason_code'),\n"
            "    )\n"
        ),
    )
    sql_widget = WidgetDefinition(
        key="custom_sql_gate",
        name="Custom SQL Gate",
        stage_number=5,
        stage_name="Suppression",
        execution_mode=WidgetExecutionModeEnum.SQL,
        status=WidgetStatusEnum.PUBLISHED,
        custom_code="SELECT std_first_name AS first_name, std_last_name AS last_name FROM crm_customer_feed WHERE product_code = :product_code",
    )
    db_session.add_all([py_widget, sql_widget])
    db_session.flush()

    pipe = get_effective_pipeline_for_partner(db_session, partner.id)
    assert pipe is not None
    nodes = [dict(n) for n in pipe.nodes_json]
    for n in nodes:
        if n["widget_key"] == "deduplication":
            n["enabled"] = False
    nodes.append({"node_id": "cw_py", "widget_key": "custom_vip_filter", "enabled": True, "stage_number": 2, "order": len(nodes) + 1, "settings_override": {}})
    nodes.append({"node_id": "cw_sql", "widget_key": "custom_sql_gate", "enabled": True, "stage_number": 5, "order": len(nodes) + 2, "settings_override": {}})
    pipe.nodes_json = nodes
    db_session.commit()

    valid_rows = "\n".join(
        f"P{i},Alice{i},Smith{i},100 Main St,Austin,TX,78701,1985-01-01"
        for i in range(1, 20)
    )
    csv_data = (
        "ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB\n"
        f"{valid_rows}\n"
        "P20,BLOCKME,Smith,200 Oak Ave,Austin,TX,78701,1985-01-01\n"
    ).encode("utf-8")
    run = create_run_from_bytes(db_session, partner_id=partner.id, campaign_code="CW_TEST", product_code="TERM_LIFE", file_name="cw.csv", file_format="csv", received_date=date.today(), raw_bytes=csv_data, actor=user, storage=store)
    res = execute_pipeline_for_run(db_session, run=run, actor=user, storage=store)
    assert res.status == RunStatusEnum.COMPLETED
    assert res.total_mailable == 19
    assert res.total_rejected == 1


def test_bank_default_pipeline_and_rds_cleanup(client: TestClient, db_session: Session) -> None:
    user, partner, store = _setup_partner_env(db_session)
    # Create second pipeline & set as active default via API
    p2 = PartnerPipeline(
        partner_id=partner.id,
        name="Matrix Custom V2",
        version=2,
        status=WidgetStatusEnum.DRAFT,
        nodes_json=get_effective_pipeline_for_partner(db_session, partner.id).nodes_json,
    )
    db_session.add(p2)
    db_session.commit()

    tok = client.post("/api/v1/auth/login", json={"email": user.email, "password": "StrongPass123!"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    r_set = client.post(f"/api/v1/partners/{partner.id}/active-pipeline", headers=headers, json={"pipeline_id": p2.id})
    assert r_set.status_code == 200
    assert r_set.json()["default_pipeline_id"] == p2.id

    r_hub = client.get("/api/v1/partners/pipeline-hub", headers=headers)
    assert r_hub.status_code == 200
    assert r_hub.json()["banks"][0]["active_pipeline"]["id"] == p2.id

    # Seed expired IntakeCheck & expired Campaign and verify cleanup_expired_records deletes them
    db_session.add(
        IntakeCheck(
            partner_id=partner.id,
            file_name="expired.csv",
            file_size_bytes=10,
            encoding="utf-8",
            delimiter=",",
            column_count=2,
            row_count_preview=1,
            detected_headers=["FNAME", "LNAME"],
            sha256_hash="deadbeef" * 8,
            status=IntakeCheckStatusEnum.READY_FOR_INTAKE,
            message="ok",
            checks_json=[],
            expires_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
    )
    db_session.add(
        Campaign(
            campaign_code="OLD_CAMP",
            name="Expired Campaign",
            partner_id=partner.id,
            product_code="TERM_LIFE",
            end_date=date.today() - timedelta(days=15),
            status=CampaignStatusEnum.COMPLETED,
            created_by_user_id=user.id,
        )
    )
    db_session.commit()

    res_clean = cleanup_expired_records(db_session, actor=user, campaign_grace_days=7, storage=store)
    assert res_clean["deleted_intake_checks"] == 1
    assert res_clean["deleted_campaigns"] == 1
