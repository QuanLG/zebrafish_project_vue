from rest_framework.throttling import AnonRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    """登录和注册端点速率限制：5次/分钟（独立 scope，不与全局 AnonRateThrottle 共享缓存键）"""
    scope = 'auth'


class StrictAuthRateThrottle(AnonRateThrottle):
    """Token 刷新端点严格限制：2次/分钟（独立 scope，不与全局 AnonRateThrottle 共享缓存键）"""
    scope = 'strict_auth'
