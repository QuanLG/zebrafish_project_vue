from django.apps import AppConfig


class UsageTrackerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'usage_tracker'
    verbose_name = '使用次数追踪'
