import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from pathlib import Path  # noqa: E402

from django.conf import settings  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402

# على استضافة serverless ممكن التجميع مايكونش اتعمل وقت البناء، فبنجمعه مرة واحدة عند أول تشغيل.
if not (Path(settings.STATIC_ROOT) / "admin").exists():
    try:
        from django.core.management import call_command

        call_command("collectstatic", "--noinput", verbosity=0)
    except Exception:  # noqa: BLE001 - لو فشل، التطبيق يكمل والـ API يشتغل
        pass

application = get_wsgi_application()
