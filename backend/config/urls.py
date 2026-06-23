from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

schema_view = get_schema_view(
    openapi.Info(
        title="Zebrafish Analysis Platform API",
        default_version='v1',
        description="斑马鱼实验数据统计分析平台 API 文档\n\n"
                    "### 认证说明\n"
                    "- 使用 `/api/users/login/` 获取 access token\n"
                    "- 点击右上角 **Authorize** 按钮，输入 `Bearer <access_token>`\n"
                    "- 所有标注 🔒 的接口需要认证",
        contact=openapi.Contact(email="admin@example.com"),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    path('admin/', admin.site.urls),

    # REST API 端点
    path('api/users/', include('user_management.urls')),
    path('api/stats/', include('multi_stats.urls')),
    path('api/usage/', include('usage_tracker.urls')),
    path('api/antioxidant/', include('antioxidant_report.urls')),
    path('api/ros/', include('ros_iod.urls')),
]

# Swagger / ReDoc 文档（仅在 DEBUG 或 ENABLE_SWAGGER 环境变量为 True 时启用）
if settings.ENABLE_SWAGGER:
    urlpatterns += [
        path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
        path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    ]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# SPA fallback — 所有非 API/非 Admin 请求返回 Vue index.html
# 生产环境：Vite build 后 frontend/dist/ 需配置为静态文件目录
urlpatterns += [
    re_path(r'^(?!api/|admin/|media/|static/).*$',
            TemplateView.as_view(template_name='index.html')),
]
