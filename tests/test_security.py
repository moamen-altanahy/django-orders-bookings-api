

def test_every_response_carries_a_content_security_policy(client):
    r = client.get("/api/health")
    policy = r.headers.get("content-security-policy", "")
    assert "default-src 'self'" in policy, policy
    assert "frame-ancestors 'none'" in policy, policy


def test_health_answers_without_the_trailing_slash(client):
    # the route resolves without a redirect; 503 here only means the test database is not up
    assert client.get("/api/health").status_code in (200, 503)


def test_health_reports_the_commit_this_build_runs(client, monkeypatch):
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "0123456789abcdef0123456789abcdef01234567")
    body = client.get("/api/health").json()
    assert body.get("commit") == "0123456789abcdef0123456789abcdef01234567", body


def test_health_is_503_when_the_database_cannot_be_reached(client, monkeypatch):
    """A health check that says ok without opening a connection is worse than no health check."""
    import config.views as views

    monkeypatch.setattr(views, "_db_ok", lambda: False)
    r = client.get("/api/health")
    assert r.status_code == 503, r.status_code
    assert r.json()["status"] == "degraded", r.json()


def test_search_path_is_pinned_on_postgres(settings):
    engine = settings.DATABASES["default"].get("ENGINE", "")
    if not engine.endswith("postgresql"):
        return
    assert settings.DATABASES["default"]["OPTIONS"]["options"] == "-c search_path=public"
