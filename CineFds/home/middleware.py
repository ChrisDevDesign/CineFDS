from django.conf import settings


class SecurityHeadersMiddleware:
    """Aplica headers de segurança HTTP e Content-Security-Policy rígida."""

    APP_CSP = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' https://fonts.googleapis.com 'unsafe-inline'; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' https: data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'"
    )

    API_DOCS_CSP = (
        "default-src 'self'; "
        "script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com 'unsafe-inline'; "
        "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net; "
        "img-src 'self' https: data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'"
    )

    PERMISSIONS_POLICY = (
        'camera=(), microphone=(), geolocation=(), payment=(), usb=()'
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        response.setdefault('Permissions-Policy', self.PERMISSIONS_POLICY)
        response.setdefault('X-Content-Type-Options', 'nosniff')
        response.setdefault(
            'Referrer-Policy',
            getattr(settings, 'SECURE_REFERRER_POLICY', 'strict-origin-when-cross-origin'),
        )

        path = request.path or '/'
        if not path.startswith('/admin/'):
            policy = self.API_DOCS_CSP if path.startswith('/api/docs') else self.APP_CSP
            if not getattr(settings, 'NOT_PROD', True):
                policy = f'{policy}; upgrade-insecure-requests'
            response.setdefault('Content-Security-Policy', policy)

        return response
