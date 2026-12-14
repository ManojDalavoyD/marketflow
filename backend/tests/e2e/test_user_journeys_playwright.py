"""End-to-end Playwright for Python browser tests for MarketFlow core user journeys.

Run locally or in CI against a live frontend/backend stack:
    set E2E_BASE_URL=http://localhost:5173
    pytest tests/e2e/test_user_journeys_playwright.py -v
"""

import os
import pytest

E2E_BASE_URL = os.getenv("E2E_BASE_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not E2E_BASE_URL,
    reason="Set E2E_BASE_URL (e.g. http://localhost:5173 or ALB URL) to run Playwright E2E tests.",
)


def test_login_dashboard_upload_and_dbm_navigation() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        # 1. Open Login page and sign in as Admin
        page.goto(f"{E2E_BASE_URL}/login", wait_until="networkidle")
        page.get_by_label("Email").fill("admin@lbg.com")
        page.get_by_label("Password").fill("StrongPass123!")
        page.get_by_role("button", name="Sign In").click()

        # 2. Verify Jobs Overview dashboard renders
        page.wait_for_url(f"{E2E_BASE_URL}/", timeout=15000)
        assert page.get_by_text("Campaign Runs & Data Quality Overview").is_visible()

        # 3. Navigate to New Job (/upload) and verify RuleSet + Multi-Suppression controls
        page.get_by_role("link", name="New Job").click()
        page.wait_for_url(f"{E2E_BASE_URL}/upload", timeout=10000)
        assert page.get_by_text("Job-Only Suppressions (Isolated to This Job)").is_visible()

        # 4. Navigate to Rules & Sandbox and verify Baseline Job dropdown
        page.get_by_role("link", name="Rules & Sandbox").click()
        page.wait_for_url(f"{E2E_BASE_URL}/rules", timeout=10000)
        assert page.get_by_text("Rules Sandbox (Dry-Run Comparison)").is_visible()

        # 5. Navigate to DBM Reports and verify Experimental US-State ML Engine (Beta)
        page.get_by_role("link", name="DBM Reports").click()
        page.wait_for_url(f"{E2E_BASE_URL}/dbm-reports", timeout=10000)
        assert page.get_by_text("DBM Team Job Reports & AI Conversion Engine").is_visible()

        browser.close()
