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
