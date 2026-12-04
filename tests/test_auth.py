from django.urls import reverse
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import Role, User

from .conftest import PASSWORD


def test_register_creates_customer_and_ignores_role_in_payload(anon_client, db):
    resp = anon_client.post(
        reverse("register"),
        {"username": "newbie", "email": "newbie@example.com", "password": PASSWORD, "role": "admin"},
        format="json",
    )
    assert resp.status_code == 201
    user = User.objects.get(username="newbie")
    assert user.role == Role.CUSTOMER
    assert resp.data["user"]["role"] == "customer"
    assert resp.data["access"] and resp.data["refresh"]


def test_register_rejects_weak_password(anon_client, db):
    resp = anon_client.post(
        reverse("register"),
        {"username": "weak", "email": "w@example.com", "password": "123"},
        format="json",
    )
    assert resp.status_code == 400
    assert "password" in resp.data


def test_login_returns_tokens_with_role_claim(make_user, anon_client):
    make_user("staff_login", Role.STAFF)
    resp = anon_client.post(
        reverse("login"), {"username": "staff_login", "password": PASSWORD}, format="json"
    )
    assert resp.status_code == 200
    claims = AccessToken(resp.data["access"])
    assert claims["role"] == "staff"
    assert claims["username"] == "staff_login"


def test_login_wrong_password_is_rejected(make_user, anon_client):
    make_user("someone")
    resp = anon_client.post(
        reverse("login"), {"username": "someone", "password": "wrong-pass-999"}, format="json"
    )
    assert resp.status_code == 401


def test_refresh_gives_new_access_token(make_user, anon_client):
    make_user("refresher")
    login = anon_client.post(
        reverse("login"), {"username": "refresher", "password": PASSWORD}, format="json"
    )
    resp = anon_client.post(reverse("refresh"), {"refresh": login.data["refresh"]}, format="json")
    assert resp.status_code == 200
    assert "access" in resp.data


def test_me_needs_a_valid_token(customer, client_as, anon_client):
    assert anon_client.get(reverse("me")).status_code == 401
    resp = client_as(customer).get(reverse("me"))
    assert resp.status_code == 200
    assert resp.data["username"] == "cust_one"
    assert resp.data["role"] == "customer"


def test_customer_cannot_manage_users(customer, client_as):
    resp = client_as(customer).get(reverse("admin-users-list"))
    assert resp.status_code == 403


def test_admin_creates_staff_user_and_deactivates_account(admin, client_as, anon_client):
    api = client_as(admin)
    created = api.post(
        reverse("admin-users-list"),
        {"username": "new_staff", "email": "s@example.com", "password": PASSWORD, "role": "staff"},
        format="json",
    )
    assert created.status_code == 201
    assert created.data["role"] == "staff"
    assert "password" not in created.data

    user_id = created.data["id"]
    patched = api.patch(reverse("admin-users-detail", args=[user_id]), {"is_active": False}, format="json")
    assert patched.status_code == 200

    login = anon_client.post(
        reverse("login"), {"username": "new_staff", "password": PASSWORD}, format="json"
    )
    assert login.status_code == 401
