"""Local end-to-end browser checks. Run with Python Playwright and a Chromium runtime."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH"), args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    for device in ("iPhone 13", "Desktop Chrome"):
        ctx = browser.new_context(**p.devices[device], accept_downloads=True)
        page = ctx.new_page()
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto((root / "index.html").as_uri())
        assert page.locator("html").get_attribute("lang") == "en"
        assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
        assert not page.locator("#sh-history-area").is_visible()
        page.locator("[data-nav=calendar]").click()
        assert page.locator("#calendar").is_visible()
        assert page.locator("#calendarGrid .fertile").count() == 0
        today = page.locator("#calendarGrid .today")
        day = today.get_attribute("data-date")
        today.click()
        page.once("dialog", lambda d: d.accept())
        page.locator("[data-action=logPeriod]").click()
        assert "period" in today.get_attribute("class").split()
        page.locator("[data-action=calendarAdd]").click()
        assert page.locator("#sh-panel").is_visible()
        assert page.locator("#sh-date").input_value() == day
        page.locator("#sh-main .sh-chip").first.click()
        assert page.locator("#sh-detail").is_visible()
        page.locator("#sh-detail-save").click()
        assert "selected" in page.locator("#sh-main .sh-chip").first.get_attribute("class")
        page.locator("#sh-save").click()
        assert not page.locator("#sh-panel").is_visible()
        page.reload()
        page.locator("[data-nav=symptoms]").click()
        page.locator("#sh-journal-legacy summary").click()
        page.locator("#sh-previous-days button").first.click()
        assert "selected" in page.locator("#sh-main .sh-chip").first.get_attribute("class")
        page.locator("#sh-close").click()
        page.locator("[data-nav=profile]").click()
        assert page.locator("#profile").is_visible()
        with page.expect_download() as download:
            page.locator("[data-action=export]").click()
        assert day in json.loads(Path(download.value.path()).read_text())["dailyJournal"]
        page.evaluate("localStorage.setItem('unrelated_test_key','keep')")
        page.once("dialog", lambda d: d.accept())
        page.locator("[data-action=delete]").click()
        page.wait_for_load_state()
        assert page.evaluate('Object.keys(localStorage).filter(k=>k.startsWith("simplyher_daily_")).length') == 0
        assert page.evaluate("localStorage.getItem('unrelated_test_key')") == "keep"
        assert not errors, errors
        print(f"PASS {device}: calendar, dated tracker, save/reopen, export/delete; no JS errors")
        ctx.close()
