import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from pathlib import Path  # noqa: E402

import django  # noqa: E402
from django.conf import settings  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402

STATIC_INIT_ERROR = None

# على استضافة serverless مفيش خطوة بناء بتجمع الملفات الثابتة، فبنجمعها مرة واحدة عند أول تشغيل
# في /tmp (المجلد الوحيد القابل للكتابة)، وبعدها WhiteNoise بيقدمها.
if not (Path(settings.STATIC_ROOT) / "admin").exists():
    try:
        django.setup()
        from django.core.management import call_command

        call_command("collectstatic", "--noinput", verbosity=0)
    except Exception as exc:  # noqa: BLE001 - لو فشل، التطبيق يكمل والـ API يشتغل
        STATIC_INIT_ERROR = f"{type(exc).__name__}: {exc}"

application = get_wsgi_application()
