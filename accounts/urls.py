from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import AdminUserViewSet, LoginView, MeView, RefreshView, RegisterView

router = SimpleRouter()
router.register("users", AdminUserViewSet, basename="admin-users")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/refresh/", RefreshView.as_view(), name="refresh"),
    path("auth/me/", MeView.as_view(), name="me"),
] + router.urls
