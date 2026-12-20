

def test_every_response_carries_a_content_security_policy(client):
    r = client.get("/api/health")
    policy = r.headers.get("content-security-policy", "")
    assert "default-src 'self'" in policy, policy
    assert "frame-ancestors 'none'" in policy, policy


def test_health_answers_without_the_trailing_slash(client):
    # the route resolves without a redirect; 503 here only means the test database is not up
    assert client.get("/api/health").status_code in (200, 503)
