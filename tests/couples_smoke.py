"""Verify manual couples sharing, privacy and share cancellation."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

url = os.environ.get("TEST_URL") or (Path(__file__).resolve().parents[1] / "index.html").as_uri()
proxy = os.environ.get("HTTPS_PROXY") if url.startswith("https:") else None
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), proxy={"server": proxy} if proxy else None, args=["--no-sandbox"])
    for device in ("iPhone 13", "Desktop Chrome"):
        ctx = browser.new_context(**p.devices[device], ignore_https_errors=bool(proxy))
        ctx.add_init_script("""localStorage.setItem('simplyher_daily_2026-03-26','{"privateEntry":"PRIVATE-IVF-SYMPTOM"}');
            window.capturedShares=[]; window.capturedCopies=[];
            Object.defineProperty(navigator,'share',{configurable:true,value:async value=>{window.capturedShares.push(value);throw new DOMException('Cancelled','AbortError')}});
            Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async value=>window.capturedCopies.push(value)}});
        """)
        page = ctx.new_page()
        page.set_default_timeout(6500)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="domcontentloaded")
        assert not page.locator("#couples").is_visible()
        page.locator("[data-nav=calendar]").click()
        page.locator(".couples-open").click()
        assert page.locator("#couples-date").input_value() == ""
        assert page.locator("#couples-preview").input_value() == ""
        assert page.locator(".couples-share").is_disabled()
        assert page.locator(".couples-copy").is_disabled()
        assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
        for value in ("2026-04-04", "2026-03-20"):
            page.locator("#couples-date").fill(value)
            page.get_by_role("button", name="Add date", exact=True).click()
        assert page.evaluate("capturedShares.length + capturedCopies.length") == 0
        expected = "Dates for us\n\n• 20 March 2026\n• 4 April 2026"
        assert page.locator("#couples-preview").input_value() == expected
        page.locator(".couples-share").click()
        assert "Sharing cancelled" in page.locator(".couples-status").inner_text()
        assert page.evaluate("capturedShares") == [{"text": expected}]
        assert page.locator("#couples-preview").input_value() == expected
        page.locator(".couples-copy").click()
        assert page.evaluate("capturedCopies") == [expected]
        assert "PRIVATE-IVF-SYMPTOM" in page.evaluate("localStorage.getItem('simplyher_daily_2026-03-26')")
        page.get_by_label("Use a discreet title").uncheck()
        assert page.locator("#couples-preview").input_value().startswith("Cycle dates to share")
        page.get_by_role("button", name="Remove 20 March 2026").click()
        assert "20 March" not in page.locator("#couples-preview").input_value()
        page.locator("[data-nav=home]").click()
        page.locator("[data-nav=calendar]").click()
        page.locator(".couples-open").click()
        assert page.locator("#couples-preview").input_value() == ""
        assert page.get_by_label("Use a discreet title").is_checked()
        page.evaluate("Object.defineProperty(navigator, 'clipboard',{value:{writeText:async()=>{throw new Error('Denied')}}})")
        page.locator("#couples-date").fill("2026-04-04")
        page.get_by_role("button", name="Add date", exact=True).click()
        page.locator(".couples-copy").click()
        assert "Use your device" in page.locator(".couples-status").inner_text()
        assert not errors, errors
        print(f"PASS {device}: opt-in, exact data, cancellation, copy fallback, reset")
        ctx.close()
