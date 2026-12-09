import math
from urllib.parse import urlencode


def parse_pagination_params(request, default_page_size=12, max_page_size=50):
    raw_page = request.GET.get('page', '1')
    raw_size = request.GET.get('page_size', str(default_page_size))

    try:
        page = int(raw_page)
        page_size = int(raw_size)
    except (TypeError, ValueError) as exc:
        raise ValueError('Parâmetros page e page_size devem ser inteiros.') from exc

    if page < 1:
        raise ValueError('O parâmetro page deve ser maior ou igual a 1.')
    if page_size < 1 or page_size > max_page_size:
        raise ValueError(f'O parâmetro page_size deve estar entre 1 e {max_page_size}.')

    return page, page_size


def paginate_queryset(request, queryset, serializer_fn, *, page=1, page_size=12):
    count = queryset.count() if hasattr(queryset, 'count') else len(queryset)
    total_pages = max(1, math.ceil(count / page_size)) if count else 1
    offset = (page - 1) * page_size
    slice_items = list(queryset[offset : offset + page_size])
    results = [serializer_fn(obj) for obj in slice_items]

    def build_url(target_page):
        params = request.GET.copy()
        params['page'] = str(target_page)
        params['page_size'] = str(page_size)
        return f'{request.path}?{urlencode(params, doseq=True)}'

    return {
        'count': count,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
        'next': build_url(page + 1) if page < total_pages else None,
        'previous': build_url(page - 1) if page > 1 and page <= total_pages + 1 else None,
        'results': results,
    }
