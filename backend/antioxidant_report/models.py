import uuid
from django.db import models
from django.conf import settings


class AntioxidantTask(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    session_key = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, default='uploaded', choices=[
        ('uploaded', '已上传'), ('configured', '已配置'),
        ('stats_done', '统计完成'), ('completed', '已完成'), ('failed', '失败')
    ])
    extract_dir = models.CharField(max_length=500)
    folders = models.JSONField(default=list)
    form_values = models.JSONField(default=dict)
    df_iod_data = models.TextField(blank=True)
    group_info_data = models.TextField(blank=True)
    con_txt = models.TextField(blank=True)
    result_txt = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'antioxidant_tasks'
        verbose_name = '抗氧化报告任务'
        verbose_name_plural = '抗氧化报告任务'
