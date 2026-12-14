from django.http import JsonResponse


def ok(data=None):
    return JsonResponse({'status': True, 'data': data, 'error': None})


def fail(error=None, errors=None):
    return JsonResponse(
        {'status': False, 'data': None, 'error': error, 'errors': errors},
        status=200,
    )


def form_errors(form):
    """把 Django Form 的 errors 转换为 {字段: [消息...]} 结构。"""
    result = {}
    for field, items in form.errors.get_json_data().items():
        result[field] = [item.get('message', '') for item in items]
    return result
