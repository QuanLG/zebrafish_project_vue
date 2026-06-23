from django.db import models
from django.conf import settings


class UsageRecord(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='用户')
    session_key = models.CharField(max_length=100, blank=True, verbose_name='匿名会话标识')
    module = models.CharField(max_length=30, verbose_name='模块名称')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='使用时间')

    class Meta:
        db_table = 'usage_records'
        verbose_name = '使用记录'
        verbose_name_plural = '使用记录'
        indexes = [
            models.Index(fields=['module'], name='idx_usage_module'),
            models.Index(fields=['session_key'], name='idx_usage_session'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['session_key', 'module'], condition=models.Q(user__isnull=True), name='unique_anonymous_usage')
        ]

    def __str__(self):
        return f"{self.user or self.session_key} - {self.module}"
