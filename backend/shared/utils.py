"""
跨模块工具函数 — 任务所有权校验 + 匿名使用限制
"""
from django.http import Http404
from usage_tracker.models import UsageRecord


def get_task_or_404(model, task_id, request):
    """根据 task_id 获取任务，校验所有权（登录用户匹配 user，匿名匹配 session_key）。

    无权限或不存在均抛出 Http404，避免信息泄露。
    """
    try:
        task = model.objects.get(id=task_id)
    except model.DoesNotExist:
        raise Http404("任务不存在")

    if request.user.is_authenticated:
        if task.user is not None and task.user != request.user:
            raise Http404("任务不存在")
    else:
        session_key = request.session.session_key or ''
        if task.session_key and task.session_key != session_key:
            raise Http404("任务不存在")

    return task


def check_usage_limit(module, request):
    """检查匿名用户使用次数限制。返回 (allowed: bool, message: str)。

    已登录用户始终 allowed=True。
    """
    if request.user.is_authenticated:
        return True, ''

    session_key = request.session.session_key or ''
    if not session_key:
        request.session.save()
        session_key = request.session.session_key
    used = UsageRecord.objects.filter(session_key=session_key, module=module).exists()

    if used:
        return False, '已达到免费使用次数限制（1次），请登录后继续使用'
    return True, ''


def record_usage(module, request):
    """记录匿名用户使用（仅在未登录时记录）"""
    if request.user.is_authenticated:
        return
    session_key = request.session.session_key or ''
    if not session_key:
        request.session.save()
        session_key = request.session.session_key
    UsageRecord.objects.get_or_create(session_key=session_key, module=module)
