"""
Swagger/OpenAPI 共享工具 — 所有 App 共用的 Schema 片段和常量
"""
from drf_yasg import openapi

# ==================== 统一响应封装 ====================


def envelope_response(data_schema=None, description="成功", code=200):
    """生成统一响应格式 {code, message, data} 的 OpenAPI schema"""
    properties = {
        'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码', example=code),
        'message': openapi.Schema(type=openapi.TYPE_STRING, description='响应消息', example='success'),
    }
    if data_schema is not None:
        properties['data'] = data_schema
    else:
        properties['data'] = openapi.Schema(type=openapi.TYPE_OBJECT, description='响应数据', nullable=True)
    return openapi.Response(
        description=description,
        schema=openapi.Schema(type=openapi.TYPE_OBJECT, properties=properties),
    )


def paginated_data_schema(item_schema):
    """生成分页响应 data 的 schema"""
    return openapi.Schema(type=openapi.TYPE_OBJECT, properties={
        'count': openapi.Schema(type=openapi.TYPE_INTEGER, description='总记录数'),
        'next': openapi.Schema(type=openapi.TYPE_STRING, description='下一页URL', nullable=True),
        'previous': openapi.Schema(type=openapi.TYPE_STRING, description='上一页URL', nullable=True),
        'results': openapi.Schema(type=openapi.TYPE_ARRAY, items=item_schema, description='结果列表'),
    })


# ==================== 通用错误响应 ====================

ERROR_400 = openapi.Response(
    '参数错误',
    openapi.Schema(type=openapi.TYPE_OBJECT, properties={
        'code': openapi.Schema(type=openapi.TYPE_INTEGER, example=400),
        'message': openapi.Schema(type=openapi.TYPE_STRING),
        'errors': openapi.Schema(type=openapi.TYPE_OBJECT, description='字段级错误详情'),
        'data': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
    }),
)

ERROR_401 = openapi.Response(
    '未认证',
    openapi.Schema(type=openapi.TYPE_OBJECT, properties={
        'code': openapi.Schema(type=openapi.TYPE_INTEGER, example=401),
        'message': openapi.Schema(type=openapi.TYPE_STRING),
        'data': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
    }),
)

ERROR_403 = openapi.Response(
    '无权限',
    openapi.Schema(type=openapi.TYPE_OBJECT, properties={
        'code': openapi.Schema(type=openapi.TYPE_INTEGER, example=403),
        'message': openapi.Schema(type=openapi.TYPE_STRING),
        'data': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
    }),
)

ERROR_404 = openapi.Response(
    '资源不存在',
    openapi.Schema(type=openapi.TYPE_OBJECT, properties={
        'code': openapi.Schema(type=openapi.TYPE_INTEGER, example=404),
        'message': openapi.Schema(type=openapi.TYPE_STRING),
        'data': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
    }),
)

ERROR_500 = openapi.Response(
    '服务器错误',
    openapi.Schema(type=openapi.TYPE_OBJECT, properties={
        'code': openapi.Schema(type=openapi.TYPE_INTEGER, example=500),
        'message': openapi.Schema(type=openapi.TYPE_STRING),
        'data': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
    }),
)

# ==================== 分组标签 ====================

TAG_USER = '用户管理'
TAG_STATS = '多指标统计分析'
TAG_ROS = 'ROS/IOD分析'
TAG_ANTIOXIDANT = '抗氧化报告'
TAG_USAGE = '使用追踪'
