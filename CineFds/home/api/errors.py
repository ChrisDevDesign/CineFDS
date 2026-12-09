from functools import wraps

from django.http import JsonResponse


def api_error(code, message, status=400, details=None, headers=None):
    payload = {
        'error': {
            'code': code,
            'message': message,
            'status': status,
            'details': details or {},
        }
    }
    response = JsonResponse(payload, status=status)
    response['Cache-Control'] = 'no-store'
    if headers:
        for k, v in headers.items():
            response[k] = str(v)
    return response


def api_login_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return api_error(
                'UNAUTHORIZED',
                'Autenticação necessária para acessar este recurso.',
                status=401,
            )
        return view_func(request, *args, **kwargs)

    return _wrapped
