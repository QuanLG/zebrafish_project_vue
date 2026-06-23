"""
统一 API 响应格式辅助函数
"""
from rest_framework.response import Response


def api_response(code=200, message='success', data=None, errors=None, http_status=None):
    """返回统一格式的 DRF Response: {code, message, data, errors}"""
    body = {'code': code, 'message': message}
    if data is not None:
        body['data'] = data
    if errors is not None:
        body['errors'] = errors
    if http_status is None:
        http_status = 200 if code < 400 else code
    return Response(body, status=http_status)
