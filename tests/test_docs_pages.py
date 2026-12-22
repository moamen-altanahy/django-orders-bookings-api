"""The reference documents have to be readable on the deployment, not only in the repository.

The status page's seventh section says the documentation exists and links to it. A link that only
resolves inside a checkout is not evidence a stranger can check, so the documents are served from
the app itself and this test keeps them served: every document listed in config.views.DOCS must
answer 200 with rendered HTML, an unknown name must 404, and the status payload must carry the axes
block the page reads its evidence links from.
"""
from __future__ import annotations

import pytest
from django.test import Client

from config.views import DOCS

client = Client()


@pytest.mark.parametrize("slug", sorted(DOCS))
def test_every_document_is_served(slug):
    response = client.get("/docs/%s" % slug)
    assert response.status_code == 200
    body = response.content.decode()
    assert "<h1" in body, "the markdown was not rendered to HTML"
    assert "## " not in body, "raw markdown leaked into the page"


def test_the_api_reference_names_real_routes():
    body = client.get("/docs/api").content.decode()
    # a route that exists in urls.py, rendered as a table row rather than left as backticks
    assert "/api/demo/sample/" in body
    assert "<table" in body


def test_the_index_lists_every_document():
    body = client.get("/docs").content.decode()
    for slug in DOCS:
        assert "/docs/%s" % slug in body


def test_an_unknown_document_is_a_404():
    assert client.get("/docs/does-not-exist").status_code == 404


@pytest.mark.django_db
def test_the_status_payload_carries_the_axes_the_page_reads():
    payload = client.get("/api/status/").json()
    axes = payload.get("axes")
    assert isinstance(axes, dict) and axes, "the page shows pending for every item without this"
    for key in ("security", "monitoring", "docs", "seed_data", "real_data", "demo_video"):
        assert key in axes, "missing axis: %s" % key
        assert axes[key].get("status") == "verified"
        assert axes[key].get("evidence") or axes[key].get("url"), "axis %s has no evidence link" % key


@pytest.mark.django_db
def test_the_demo_buttons_are_not_refused_by_csrf():
    """Every guided-demo POST is a button on /demo: a CSRF refusal is a button that looks broken.

    Django refuses a POST without a token by default, and these routes are meant to be pressed by a
    visitor who has no token and no account. The check runs with CSRF enforcement on, so a route that
    loses its exemption fails here rather than in front of the visitor.
    """
    from django.test import Client as CsrfClient

    client = CsrfClient(enforce_csrf_checks=True)
    for path in ("/api/demo/write/", "/api/demo/limited/", "/api/demo/rollback/"):
        response = client.post(path, data="{}", content_type="application/json")
        assert response.status_code != 403, "%s refused the visitor with a CSRF failure" % path
