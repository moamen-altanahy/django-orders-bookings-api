"""The browser suite: the page a visitor opens, driven in a real Chromium.

The other suites talk HTTP or use Django's test client. This one loads the served page, waits for
its own JavaScript to fill the status strip, follows the API root the page links to, and checks the
page leaves no script errors. It needs a running server (BASE_URL, default http://127.0.0.1:8000)
and is marked `browser` so the plain coverage run does not try to start one.
"""
import os

import pytest

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
HEADING = "Orders and Bookings API"

pytestmark = pytest.mark.browser

sync_api = pytest.importorskip(
    "playwright.sync_api", reason="the browser suite needs the playwright package"
)


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(base_url=BASE)
        pg = context.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        pg.failures = errors
        yield pg
        browser.close()


def test_the_page_renders_its_heading(page):
    response = page.goto("/", wait_until="domcontentloaded")
    assert response is not None and response.status == 200
    page.wait_for_selector("h1", state="visible", timeout=20000)
    assert HEADING in page.locator("h1").first.inner_text()


def test_the_status_strip_is_filled_by_the_page(page):
    page.goto("/", wait_until="domcontentloaded")
    page.wait_for_selector("#testcount", state="visible", timeout=20000)
    # The strip starts as the bare word "tests" and the page's own fetch replaces it with a count.
    # Poll for a digit rather than matching inside a JavaScript expression, so the check reads the
    # same text a person sees.
    value = ""
    for _ in range(100):
        value = page.locator("#testcount").inner_text()
        if any(ch.isdigit() for ch in value):
            break
        page.wait_for_timeout(250)
    assert any(ch.isdigit() for ch in value), f"the test count stayed at {value!r}"
    assert page.locator("#status").inner_text().strip() != ""


def test_the_health_endpoint_answers_for_the_browser(page):
    response = page.request.get("/api/health")
    assert response.status == 200
    body = response.json()
    assert body.get("status") in {"ok", "healthy"} or body.get("ok") is True


def test_the_api_root_is_browsable(page):
    response = page.request.get("/api/")
    assert response.status == 200
    assert isinstance(response.json(), dict)


def test_the_page_leaves_no_script_errors(page):
    page.goto("/", wait_until="domcontentloaded")
    page.wait_for_selector("h1", state="visible", timeout=20000)
    assert page.failures == [], "\n".join(page.failures)
