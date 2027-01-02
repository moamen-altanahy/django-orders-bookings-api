"""The status page is a page whose script must actually run.

It shipped with an orphan fragment after a duplicated block, which is a syntax error: the whole
script failed to parse, so the badge sat on "checking…" forever and none of the nine sections ever
rendered, on a page whose app was answering fine. A page that looks like it is still loading is worse
than one that says it is broken.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest


def test_the_status_page_script_parses(client):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here; CI runs this")

    html = client.get("/status").content.decode()
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert scripts, "the status page carries no script at all"

    path = Path(tempfile.mkdtemp(prefix="status-page-")) / "page.js"
    path.write_text("\n".join(scripts), encoding="utf-8")
    result = subprocess.run([node, "--check", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, "the status page script does not parse:\n" + result.stderr[-2000:]


def test_the_numbers_answer_with_and_without_the_trailing_slash(client, db):
    # the page fetches the canonical path, but a reader (or a check) should not have to follow a
    # redirect to get the numbers
    for path in ("/api/status", "/api/status/"):
        r = client.get(path)
        assert r.status_code == 200, (path, r.status_code)
        body = r.json()
        assert "ci" in body and "live" in body, (path, list(body)[:8])

def test_the_status_page_renders_its_sections(client):
    """The script has to do its job, not just parse: badge off the placeholder, nine blocks drawn."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here; CI runs this")

    import json

    html = client.get("/status").text
    payload = client.get("/api/status/").text
    work = Path(tempfile.mkdtemp(prefix="status-render-"))
    page, data = work / "page.html", work / "payload.json"
    page.write_text(html, encoding="utf-8")
    data.write_text(payload, encoding="utf-8")
    harness = Path(__file__).resolve().parent / "status_page_harness.mjs"

    result = subprocess.run([node, str(harness), str(page), str(data)], capture_output=True, text=True)
    assert result.stdout.strip(), result.stderr[-1500:]
    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out.get("ok"), out
    assert out["badge"] and out["badge"] != "checking…", out
    assert out["rendered"] >= 9, out

def test_no_typed_test_count_survives_in_the_page(client):
    """A number typed into the page is how a badge, the app and a CV end up disagreeing."""
    import re

    html = client.get("/").text
    typed = re.findall(r"\d+\s*(?:→|->|to)\s*\d+\s*tests", html)
    assert not typed, "the page still carries a typed test count: %s" % typed
    assert "CFG.tests" not in html, "the badge still prints CFG.tests"
    assert "fetch('/api/status/'" in html, "the badge does not read the count from the status endpoint"
    assert "testcount" in html, "the badge has no element for the measured count"


@pytest.mark.django_db
def test_a_p95_from_five_requests_is_not_published_as_the_apps_own(client):
    """Over a handful of samples one slow hit is the whole p95, so the page withholds it until 30."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here; CI runs this")

    import json

    payload = json.loads(client.get("/api/status/").text)
    payload["ci"] = dict(payload.get("ci") or {}, load={"p95Ms": 159.8, "requests": 300, "concurrency": 15, "errors": 0})
    payload["perf"] = {"server": {"requests": 5, "p50Ms": 36.3, "p95Ms": 1942.2, "firstRequestMs": 1918.7,
                                  "firstRequestPath": "/api/status/", "window": 500, "errors": 0,
                                  "measuredBy": "the app itself, per instance"}}
    work = Path(tempfile.mkdtemp(prefix="status-small-"))
    page, data = work / "page.html", work / "payload.json"
    page.write_text(client.get("/status").content.decode(), encoding="utf-8")
    data.write_text(json.dumps(payload), encoding="utf-8")
    result = subprocess.run([node, str(Path(__file__).parent / "status_page_harness.mjs"), str(page), str(data)],
                            capture_output=True, text=True)
    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out["ok"], out
    section = out["texts"][4]
    assert "159.8" in section, section
    assert "p95 1942.2" not in section, section
    assert "p50 36.3" not in section, "a percentile from five requests is not published: " + section
    assert "answered 5 requests" in section, section
    assert "once it has answered 30" in section, section

def test_a_pending_section_never_sits_under_a_passing_badge(client):
    """The badge is the page's claim about all nine rows, so a row without evidence must move it."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here; CI runs this")

    import json

    payload = json.loads(client.get("/api/status/").text)
    axes = dict(payload.get("axes") or {})
    axes.pop("monitoring", None)          # one row loses its evidence, everything else stays green
    payload["axes"] = axes
    work = Path(tempfile.mkdtemp(prefix="status-pending-"))
    page, data = work / "page.html", work / "payload.json"
    page.write_text(client.get("/status").content.decode(), encoding="utf-8")
    data.write_text(json.dumps(payload), encoding="utf-8")
    result = subprocess.run([node, str(Path(__file__).parent / "status_page_harness.mjs"), str(page), str(data)],
                            capture_output=True, text=True)
    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out["ok"], out
    # The invariant is one-directional: a row without evidence can never sit under a passing
    # badge. Which wording replaces it depends on the health answer, and the harness runs without
    # a database, so it may read Degraded here.
    assert "All checks passing" not in out["badge"], out["badge"]
