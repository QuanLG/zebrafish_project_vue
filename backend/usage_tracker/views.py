from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import UsageRecord
from shared.swagger import envelope_response, ERROR_400, TAG_USAGE

MODULES = ['ros_iod', 'multi_stats', 'antioxidant_report']


class UsageCheckView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='检查使用次数 — 查询匿名用户是否还有免费使用次数',
        manual_parameters=[
            openapi.Parameter('module', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              required=True, enum=MODULES, description='功能模块名称'),
        ],
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'allowed': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='是否允许使用'),
                'remaining': openapi.Schema(type=openapi.TYPE_INTEGER, description='剩余次数，-1表示无限制'),
            })),
            400: ERROR_400,
        },
        tags=[TAG_USAGE],
    )
    def get(self, request):
        module = request.query_params.get('module', '')
        if module not in MODULES:
            return Response({'code': 400, 'message': 'Invalid module', 'data': None}, status=400)
        if request.user.is_authenticated:
            return Response({'code': 200, 'message': '已登录用户不限制使用次数', 'data': {'allowed': True, 'remaining': -1}})
        session_key = request.session.session_key or ''
        used = UsageRecord.objects.filter(session_key=session_key, module=module).exists()
        if used:
            return Response({'code': 200, 'message': '已达到免费使用次数限制（1次），请登录后继续使用', 'data': {'allowed': False, 'remaining': 0}})
        return Response({'code': 200, 'message': '您有 1 次免费使用机会', 'data': {'allowed': True, 'remaining': 1}})


class UsageRecordView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='记录使用 — 记录匿名用户的一次功能使用',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['module'], properties={
            'module': openapi.Schema(type=openapi.TYPE_STRING, enum=MODULES, description='功能模块名称'),
        }),
        responses={
            200: envelope_response(description='记录成功'),
            400: ERROR_400,
        },
        tags=[TAG_USAGE],
    )
    def post(self, request):
        module = request.data.get('module', '')
        if module not in MODULES:
            return Response({'code': 400, 'message': 'Invalid module', 'data': None}, status=400)
        if request.user.is_authenticated:
            return Response({'code': 200, 'message': '已登录用户无需记录', 'data': None})
        session_key = request.session.session_key or ''
        UsageRecord.objects.get_or_create(session_key=session_key, module=module)
        return Response({'code': 200, 'message': '记录成功', 'data': None})
