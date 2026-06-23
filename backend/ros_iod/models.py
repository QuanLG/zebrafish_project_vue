import uuid
from django.db import models
from django.conf import settings


class RosAnalysisTask(models.Model):
    """ROS IOD 分析任务 - 存储上传的 ZIP 数据和分析状态"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='用户')
    session_key = models.CharField(max_length=100, blank=True, verbose_name='匿名会话标识')
    status = models.CharField(max_length=20, default='uploaded', choices=[
        ('uploaded', '已上传'), ('processing', '处理中'),
        ('completed', '已完成'), ('failed', '失败')
    ], verbose_name='状态')
    extract_dir = models.CharField(max_length=500, verbose_name='解压目录')
    folders = models.JSONField(default=list, verbose_name='文件夹列表')
    results_dir = models.CharField(max_length=500, null=True, blank=True, verbose_name='结果目录')
    total_videos = models.IntegerField(default=0, verbose_name='总视频数')
    success_count = models.IntegerField(default=0, verbose_name='成功数量')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'ros_analysis_tasks'
        verbose_name = 'ROS分析任务'
        verbose_name_plural = 'ROS分析任务'
        ordering = ['-created_at']

    def __str__(self):
        return f"ROS分析任务 {self.id} - {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
