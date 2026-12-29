"""Opt-in browser smoke against a running local SesameFlow server.

Usage: SESAMEFLOW_BASE_URL=http://127.0.0.1:8000 python tests/ui_smoke.py
Requires Playwright and a system Chromium (or configured CHROMIUM_PATH).
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = os.getenv("SESAMEFLOW_BASE_URL", "http://127.0.0.1:8000")
BROWSER = os.getenv("CHROMIUM_PATH")
LIVE = os.getenv("VERIFY_LIVE") == "1"
SHOTS = Path(os.getenv("SESAMEFLOW_SCREENSHOT_DIR", "reports/screenshots"))


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    console_errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=BROWSER, headless=True, args=["--no-sandbox"])
        print("Chromium",browser.version,flush=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("pageerror", lambda error: console_errors.append(str(error)))
        failures = []
        page.on("response",lambda r: failures.append((r.status,r.url.split("?")[0])) if r.status>=400 else None)
        page.goto(URL)
        expect(page.locator("#health-badge")).to_have_text("● Service online", timeout=10000)
        page.screenshot(path=str(SHOTS / "01-overview.png"), full_page=True)
        page.locator("#account-button").click()
        page.locator('[data-role="analyst"]').click()
        page.locator("#login-form").get_by_role("button", name="Sign in").click()
        expect(page.locator("#account-button")).to_contain_text("analyst")
        page.locator('[data-workflow="sales"]').click()
        page.locator("#seed-button").click()
        expect(page.locator("#data-message")).to_contain_text("Snapshot loaded", timeout=90000)
        original_snapshot = page.locator("#snapshot").input_value()
        if LIVE:
            page.locator("#workflow").select_option("")
            page.locator("#request").fill("Audit the sales pipeline")
        page.locator("#run-submit").click()
        expect(page.locator("#page-findings")).to_have_class("page active", timeout=90000)
        expect(page.locator("#result-summary")).to_contain_text("Sales Operations")
        expect(page.locator("#findings-card")).to_be_visible()
        sort = page.get_by_role("button", name="Sort by severity")
        sort.press("Enter")
        expect(page.locator("th[aria-sort]")).to_have_attribute("aria-sort", "descending")
        expect(page.locator("#finding-body tr:first-child td:nth-child(2)")).to_have_text("High")
        sort.press("Space")
        expect(page.locator("th[aria-sort]")).to_have_attribute("aria-sort", "ascending")
        expect(page.locator("#finding-body tr:first-child td:nth-child(2)")).to_have_text("Medium")
        expect(page.locator("#result-metrics")).to_contain_text("recorded probability")
        page.locator("#finding-query").fill("S-04")
        expect(page.locator("#finding-count")).to_have_text("12 of 118 findings")
        page.locator("#finding-body summary").first.click()
        expect(page.locator("#finding-body pre").first).to_contain_text("probability_bps")
        if LIVE:
            expect(page.locator("#mode-badge")).to_have_text("Mode: Local")
        page.screenshot(path=str(SHOTS / "02-sales-findings.png"), full_page=True)
        page.locator("#go-review").click()
        page.locator("#review-switch").click()
        page.locator("#login-form").get_by_role("button", name="Sign in").click()
        expect(page.locator("#account-button")).to_contain_text("reviewer")
        page.locator("#review-status").select_option("proposed")
        pager = page.locator("#review-pages")
        pager.get_by_role("button", name="Next").click()
        expect(pager).to_contain_text("Page 2 of 2")
        expect(page.locator(".proposal")).to_have_count(2)
        pager.get_by_role("button", name="Previous").click()
        expect(pager).to_contain_text("Page 1 of 2")
        proposal = page.locator(".proposal").first
        expect(proposal).to_be_visible(timeout=15000)
        proposal_id = proposal.get_attribute("data-proposal-id")
        proposal.locator("textarea").fill("Verified synthetic stage policy against evidence.")
        proposal.get_by_role("button", name="Approve", exact=True).click()
        expect(page.locator("#toast")).to_contain_text("Decision recorded.")
        page.locator("#review-status").select_option("approved")
        approved = page.locator('[data-proposal-id="' + proposal_id + '"]')
        expect(approved).to_be_visible()
        page.screenshot(path=str(SHOTS / "03-review.png"), full_page=True)
        approved.get_by_role("button", name="Apply approved change").click()
        expect(page.locator("#toast")).to_contain_text("Applied to sandbox")
        page.locator("#review-status").select_option("applied")
        expect(page.locator('[data-proposal-id="' + proposal_id + '"]')).to_contain_text("Applied")
        page.locator('.nav-btn[data-page="audit"]').click()
        expect(page.locator("#audit-events")).to_contain_text("Proposal Applied")
        expect(page.locator("#ops-summary")).to_contain_text("Sales Operations")
        expect(page.locator("#ops-summary")).to_contain_text("Approval rate")
        expect(page.locator("#ops-summary")).to_contain_text("P95 (ms)")
        page.screenshot(path=str(SHOTS / "04-audit.png"), full_page=True)
        page.locator("#account-button").click()
        page.locator('[data-role="analyst"]').click()
        page.locator("#login-form").get_by_role("button", name="Sign in").click()
        expect(page.locator("#account-button")).to_contain_text("analyst")
        expect(page.locator("#ops-summary")).to_be_empty()
        expect(page.locator("#ops-panel")).to_be_hidden()
        expect(page.locator("#audit-events")).not_to_contain_text("Proposal Applied")
        page.locator('.nav-btn[data-page="findings"]').click()
        page.locator("#load-run").click()
        expect(page.locator("#recompute-btn")).to_be_enabled()
        page.locator("#recompute-btn").click()
        expect(page.locator("#page-run")).to_have_class("page active")
        assert page.locator("#snapshot").input_value()!=original_snapshot
        page.locator("#run-submit").click()
        expect(page.locator("#page-findings")).to_have_class("page active", timeout=90000)
        page.locator("#finding-query").fill("S-04")
        expect(page.locator("#finding-count")).to_have_text("11 of 112 findings")
        for workflow, name in (("finance", "Finance Intelligence"), ("catalog", "Catalog Intelligence")):
            page.locator('.nav-btn[data-page="overview"]').click()
            page.locator('[data-workflow="' + workflow + '"]').click()
            if LIVE:
                page.locator("#workflow").select_option("")
                page.locator("#request").fill({"finance":"Reconcile invoices and receipts","catalog":"Review course metadata and taxonomy tags"}[workflow])
            page.locator("#run-submit").click()
            expect(page.locator("#result-summary")).to_contain_text(name, timeout=90000)
            expect(page.locator("#findings-card")).to_be_visible()
            if LIVE:
                expect(page.locator("#mode-badge")).to_have_text("Mode: Local")
            if workflow == "finance":
                expect(page.locator("#result-metrics .metric").filter(has_text="Aging").locator("dd").first).to_contain_text("$")
            page.screenshot(path=str(SHOTS / (workflow + ".png")), full_page=True)
        with page.expect_download() as event:
            page.locator("#export-csv").click()
        assert event.value.suggested_filename.endswith(".csv")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator('.nav-btn[data-page="overview"]').click()
        page.screenshot(path=str(SHOTS / "05-mobile.png"), full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile horizontal overflow"
        page.locator("#account-button").click()
        page.locator('[data-role="admin"]').click()
        page.locator("#login-form").get_by_role("button", name="Sign in").click()
        expect(page.locator("#account-button")).to_contain_text("admin")
        page.locator('.nav-btn[data-page="audit"]').click()
        expect(page.locator("#ops-summary")).to_contain_text("Catalog Intelligence")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile audit overflow"
        page.locator("#account-button").click()
        page.locator("#logout-button").click()
        expect(page.locator("#ops-panel")).to_be_hidden()
        expect(page.locator("#ops-summary")).to_be_empty()
        assert not failures, failures
        assert not console_errors, console_errors
        browser.close()
    print("PASS: browser sign-in, seed, sales evidence, keyboard sorting, queue pagination, reviewer decision/apply, metrics, role isolation, audit and recomputation, finance, catalog, CSV download, mobile viewport")


if __name__ == "__main__":
    main()
