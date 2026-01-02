

from django.conf import settings
from django.apps import AppConfig

from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"

    def ready(self):
        import apps.core.signals  # noqa
        import apps.core.webhooks # noqa
        

        
