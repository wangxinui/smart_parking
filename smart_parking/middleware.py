import logging

from django.http import JsonResponse

logger = logging.getLogger(__name__)


class AjaxErrorMiddleware:
    """统一将 Ajax 接口异常转换为 HTTP 200 + status=false，避免前端拿到 500。"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        is_ajax = (
            request.path.startswith('/api/')
            or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        )
        if not is_ajax:
            return None
        logger.exception('Ajax 接口异常: %s', request.path)
        return JsonResponse(
            {'status': False, 'data': None, 'error': f'服务器内部错误：{exception}'},
            status=200,
        )
