from django.conf import settings
from rest_framework.throttling import UserRateThrottle


class PerUserRateThrottle(UserRateThrottle):
    """حد لعدد الطلبات لكل مستخدم (أو لكل IP لو مش مسجل دخول).

    المعدل بيتقري من PER_USER_RATE_LIMIT في الإعدادات، فممكن يتغير من غير ما نعيد تشغيل الكود.
    """

    scope = "user"

    def get_rate(self):
        return settings.PER_USER_RATE_LIMIT
