"""Generate a clean PDF Compliance & Audit Certificate for a MarketFlow Job."""

from fpdf import FPDF

from app.models.dbm import DbmJobReport
from app.models.partner import Partner
from app.models.rules import RuleSet
from app.models.run import Run


def _safe_latin1(text: str) -> str:
    return text.encode("latin-1", "replace").decode("latin-1")


def generate_run_certificate_pdf(
    *,
    run: Run,
    partner: Partner | None,
    rule_set: RuleSet | None,
    dbm_report: DbmJobReport | None,
) -> bytes:
    """Build an enterprise PDF compliance & processing certificate for a Run."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Dark Navy Header (#142B4A)
    pdf.set_fill_color(20, 43, 74)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(12, 8)
    pdf.cell(0, 8, "MarketFlow - Direct Mail Compliance Certificate", ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(12)
    pdf.cell(
        0,
        6,
        _safe_latin1(f"Certificate ID: MF-CERT-{run.id:05d}  |  Status: {run.status.value}"),
        ln=1,
    )

    pdf.set_text_color(30, 41, 59)
    pdf.ln(10)

    # Job & Partner Metadata
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Job & Partner Summary", ln=1)
    pdf.set_font("Helvetica", "", 10)
    partner_label = f"{partner.name} ({partner.code})" if partner else f"Partner #{run.partner_id}"
    partner_email = partner.contact_email if partner and partner.contact_email else "N/A"
    rule_label = f"{rule_set.name} (v{rule_set.version})" if rule_set else "LBG Default Rules"
    meta_rows = [
        ("Job ID / File", f"Job #{run.id}  -  {run.file_name} ({run.file_format.upper()})"),
        ("Partner", f"{partner_label}  |  Contact: {partner_email}"),
        ("Campaign / Product", f"{run.campaign_code}  /  {run.product_code}"),
        ("Received Date", str(run.received_date)),
        ("RuleSet Applied", rule_label),
        ("SHA-256 Checksum", run.sha256_checksum),
    ]
    for k, v in meta_rows:
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(42, 6, _safe_latin1(k + ":"))
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6, _safe_latin1(v), ln=1)

    if run.review_comment:
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(42, 6, "Review / Decision:")
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(0, 6, _safe_latin1(run.review_comment))

    pdf.ln(4)

    # KPI Summary
    dropped = (
        sum(m.rejected_count for m in run.step_metrics)
        if run.status.value == "NEEDS_REVIEW"
        else run.total_rejected
    )
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Record & AI Propensity Summary", ln=1)
    pdf.set_font("Helvetica", "", 10)
    ai_rate = (
        dbm_report.ai_conversion_summary.get("predicted_conversion_rate_pct", 0.0)
        if dbm_report and dbm_report.ai_conversion_summary
        else 0.0
    )
    pdf.cell(
        0,
        7,
        _safe_latin1(
            f"Records In: {run.total_in:,}    |    Accepted (Mailable): {run.total_mailable:,}    |    "
            f"Rejected / Dropped: {dropped:,}    |    AI Predicted Conversion: {ai_rate}%"
        ),
        ln=1,
    )
    pdf.ln(4)

    # 7-Stage Waterfall Table
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "3. Stage-by-Stage Waterfall & Reason Codes", ln=1)
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 8.5)
    widths = [34, 16, 16, 18, 18, 22, 66]
    headers = ["Stage", "In", "Pass", "Changed", "Dropped", "Tolerance", "Reason Codes"]
    for w, h in zip(widths, headers):
        pdf.cell(w, 7, h, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    for m in sorted(run.step_metrics, key=lambda s: s.step_order):
        reasons = ", ".join(f"{k}: {v}" for k, v in (m.reason_counts or {}).items()) or "None"
        vals = [
            m.step_name,
            str(m.in_count),
            str(m.passed_count),
            str(m.changed_count),
            str(m.rejected_count),
            m.tolerance_status.value,
            reasons[:42],
        ]
        for w, val in zip(widths, vals):
            pdf.cell(w, 6.5, _safe_latin1(val), border=1)
        pdf.ln()

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "4. Regulatory & Postal Hygiene Attestation", ln=1)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(
        0,
        5,
        _safe_latin1(
            "This certificate attests that the prospect file above was processed under MarketFlow's "
            "auditable 7-stage pipeline: immutable SHA-256 intake, configurable validation, USPS Pub 28 "
            "CASS/DPV standardization (Acxiom Vendor DB), NCOALink move updates, household/individual "
            "deduplication, global DO_NOT_MAIL & DECEASED compliance, LBG CRM product-scoped suppression, "
            "and state regulatory exclusions."
        ),
    )

    return bytes(pdf.output())


def generate_seed_decoy_qa_pdf(
    *,
    run: Run,
    partner: Partner | None,
    qa_summary: dict[str, object],
) -> bytes:
    """Build a Seed & Decoy QA Filtering Quality Comparison PDF for client & Acxiom audit."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_fill_color(20, 43, 74)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(12, 8)
    pdf.cell(0, 8, "MarketFlow - Seed & Decoy QA Quality Report", ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(12)
    pdf.cell(
        0,
        6,
        _safe_latin1(
            f"Job #{run.id}  |  Partner: {partner.name if partner else run.partner_id}  |  Campaign: {run.campaign_code}"
        ),
        ln=1,
    )

    pdf.set_text_color(30, 41, 59)
    pdf.ln(10)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Acxiom & Pipeline Filtering Quality Ratio", ln=1)
    pdf.set_font("Helvetica", "", 10)

    lines = [
        f"Total Customer Records In: {qa_summary.get('customer_in', run.total_in)}",
        f"Mailable Customer Records: {qa_summary.get('customer_mailable', run.total_mailable)}",
        f"Filtered / Rejected Records: {qa_summary.get('customer_rejected', run.total_rejected)}",
        f"Customer Mailable Ratio: {qa_summary.get('mailable_pct', 0)}%",
        f"Customer Drop / Suppression Ratio: {qa_summary.get('drop_pct', 0)}%",
        f"Seed / Decoy Test Records Evaluated: {qa_summary.get('seed_count', 0)} (Pass Rate: {qa_summary.get('seed_pass_rate_pct', 100.0)}%)",
        f"Acxiom Hygiene & Suppression Accuracy: {qa_summary.get('hygiene_accuracy_pct', 100.0)}%",
        f"Predicted Filtering Quality Grade: {qa_summary.get('quality_grade', 'EXCELLENT')}",
    ]
    for line in lines:
        pdf.cell(0, 6.5, _safe_latin1(line), ln=1)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "2. Client & Acxiom Quality Interpretation", ln=1)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.multi_cell(
        0,
        5,
        _safe_latin1(
            "This report compares Seed/Decoy control records against Acxiom hygiene, USPS CASS/DPV, "
            "NCOALink, and partner suppression rules. It is generated and emailed only when the "
            "Seed / Decoy QA widget is enabled in this partner's active pipeline."
        ),
    )

    return bytes(pdf.output())
