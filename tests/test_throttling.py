from django.urls import reverse


def test_user_gets_429_after_limit(customer, client_as, settings):
    settings.PER_USER_RATE_LIMIT = "3/min"
    api = client_as(customer)
    for _ in range(3):
        assert api.get(reverse("me")).status_code == 200
    blocked = api.get(reverse("me"))
    assert blocked.status_code == 429
    assert blocked.has_header("Retry-After")


def test_limit_is_per_user_not_global(customer, other_customer, client_as, settings):
    settings.PER_USER_RATE_LIMIT = "2/min"
    first = client_as(customer)
    second = client_as(other_customer)
    assert first.get(reverse("me")).status_code == 200
    assert first.get(reverse("me")).status_code == 200
    assert first.get(reverse("me")).status_code == 429
    # المستخدم التاني عنده عداده لوحده
    assert second.get(reverse("me")).status_code == 200


def test_default_rate_setting_is_loaded(settings):
    from accounts.throttling import PerUserRateThrottle

    assert PerUserRateThrottle().get_rate() == settings.PER_USER_RATE_LIMIT
