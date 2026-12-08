from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class PerUserRateThrottle(UserRateThrottle):
    """حد لعدد الطلبات لكل مستخدم (أو لكل IP لو مش مسجل دخول).

    المعدل بيتقري من PER_USER_RATE_LIMIT في الإعدادات، فممكن يتغير من غير ما نعيد تشغيل الكود.
    """

    scope = "user"

    def get_rate(self):
        return settings.PER_USER_RATE_LIMIT


class AuthRateThrottle(SimpleRateThrottle):
    """حد لمحاولات الدخول والتسجيل لكل IP.

    من غير الحد ده، الباسوردات بتتجرب بسرعة من سكربت واحد. الحد بيتقري من
    AUTH_RATE_LIMIT في الإعدادات (افتراضي 10 في الدقيقة).
    """

    scope = "auth"

    def get_rate(self):
        return settings.AUTH_RATE_LIMIT

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
