"""Optional end-to-end test using installed Chrome and Playwright."""

import tempfile
import threading
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app import dashboard

with tempfile.TemporaryDirectory() as root, sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    server = make_server("127.0.0.1", 0, dashboard(Path(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        page = browser.new_page(viewport={"width": 1320, "height": 920})
        errors = []
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("response", lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None)
        page.set_default_timeout(9000)
        page.goto(url)

        def button(text):
            page.get_by_role("button", name=text).first.click()

        def download(locator):
            with page.expect_download() as waiter:
                locator.click()
            with zipfile.ZipFile(waiter.value.path()) as z:
                assert z.testzip() is None
                print(z.namelist()[:4])
            return waiter.value.path()

        button("Review a sample")
        page.locator("[name=role_p1b1]").select_option("heading")
        page.locator("[name=text_p1b2]").fill("గ్రంథాలయ శిక్షణ")
        page.locator("[name=text_p1b6]").fill("पंजीकरण")
        page.locator("[name=role_p1b6]").select_option("subheading")
        page.locator("[name=role_p1b7]").select_option("link")
        page.locator("[name=href_p1b7]").fill("https://example.org/workshop")
        for c in page.locator("#editor [type=checkbox]").all():
            c.check()
        button("Save review")
        page.locator("[name=privacy]").check()
        download(page.get_by_text("Approve & export"))
        page.set_viewport_size({"width": 375, "height": 810})
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert not errors, errors
    finally:
        server.shutdown()
        browser.close()
