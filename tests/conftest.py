import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import Role, User
from accounts.serializers import RoleTokenObtainPairSerializer

PASSWORD = "StrongPass123!"


@pytest.fixture(autouse=True)
def _clear_cache():
    # عدادات الـ rate limit بتتخزن في الكاش، فنفضيه قبل وبعد كل اختبار
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def make_user(db):
    def _make(username, role=Role.CUSTOMER, password=PASSWORD):
        return User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password=password,
            role=role,
        )

    return _make


@pytest.fixture
def client_as():
    """بيرجع client بتوكن JWT حقيقي للمستخدم، من غير force_authenticate."""

    def _client(user):
        token = RoleTokenObtainPairSerializer.get_token(user).access_token
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    return _client


@pytest.fixture
def anon_client():
    return APIClient()


@pytest.fixture
def customer(make_user):
    return make_user("cust_one")


@pytest.fixture
def other_customer(make_user):
    return make_user("cust_two")


@pytest.fixture
def staff(make_user):
    return make_user("staff_one", Role.STAFF)


@pytest.fixture
def admin(make_user):
    return make_user("admin_one", Role.ADMIN)
