import hashlib
import time

from django.conf import settings
from django.core.cache import cache


def get_client_ip(request):
    """Extrai o IP do cliente a partir da direita no XFF conforme proxies confiáveis."""
    trust_xff = getattr(settings, 'RATELIMIT_TRUST_X_FORWARDED_FOR', False)
    if trust_xff:
        xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
        parts = [p.strip() for p in xff.split(',') if p.strip()]
        if parts:
            trusted_hops = max(1, int(getattr(settings, 'RATELIMIT_TRUSTED_PROXY_COUNT', 1)))
            idx = max(0, len(parts) - trusted_hops)
            return parts[idx]
    return (request.META.get('REMOTE_ADDR') or '127.0.0.1').strip()


def _bucket_key(scope, identifier, window):
    now = int(time.time())
    bucket = now // window
    digest = hashlib.sha256(f'{scope}:{identifier}'.encode('utf-8')).hexdigest()[:32]
    retry_after = max(1, window - (now % window))
    return f'rl:{scope}:{bucket}:{digest}', retry_after


def is_rate_limited(scope, identifier, limit, window):
    key, retry_after = _bucket_key(scope, identifier, window)
    current = cache.get(key, 0)
    if current >= limit:
        return True, retry_after
    return False, 0


def record_rate_hit(scope, identifier, limit, window):
    """Incrementa contador no bucket atual e retorna (blocked, retry_after)."""
    key, retry_after = _bucket_key(scope, identifier, window)
    cache.add(key, 0, timeout=window + 2)
    try:
        current = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window + 2)
        current = 1
    if current > limit:
        return True, retry_after
    return False, 0


def reset_rate_limit(scope, identifier, window):
    key, _ = _bucket_key(scope, identifier, window)
    cache.delete(key)
