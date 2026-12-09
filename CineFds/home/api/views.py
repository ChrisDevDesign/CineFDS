from datetime import date
import json
import uuid

from django.db.models import Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import render

from home.models import Movie, Order, Session
from home.ratelimit import get_client_ip, record_rate_hit
from home.services.reservations import (
    HoldLimitError,
    SeatConflictError,
    SessionInactiveError,
    acquire_seat_holds,
    get_session_seat_map,
    release_seat_holds,
)
from home.services.scheduling import upcoming_sessions_qs

from .errors import api_error, api_login_required
from .openapi import build_openapi_schema
from .pagination import paginate_queryset, parse_pagination_params
from .serializers import serialize_movie, serialize_order, serialize_room

ALLOWED_MOVIE_ORDERINGS = {
    'movie_name',
    '-movie_name',
    'price',
    '-price',
    'rating',
    '-rating',
    '-created_at',
    'created_at',
}


def _check_api_write_rate_limit(request):
    ip = get_client_ip(request)
    if request.user.is_authenticated:
        blocked_u, retry_u = record_rate_hit('api_write_user', str(request.user.pk), 30, 60)
        if blocked_u:
            return api_error(
                'RATE_LIMIT_EXCEEDED',
                'Muitas requisições em sequência. Tente novamente em instantes.',
                status=429,
                details={'retry_after': retry_u},
                headers={'Retry-After': retry_u},
            )
        blocked_ip, retry_ip = record_rate_hit('api_write_ip', ip, 60, 60)
        if blocked_ip:
            return api_error(
                'RATE_LIMIT_EXCEEDED',
                'Muitas requisições em sequência. Tente novamente em instantes.',
                status=429,
                details={'retry_after': retry_ip},
                headers={'Retry-After': retry_ip},
            )
    else:
        blocked, retry = record_rate_hit('api_write_anon', ip, 15, 60)
        if blocked:
            return api_error(
                'RATE_LIMIT_EXCEEDED',
                'Muitas requisições em sequência. Tente novamente em instantes.',
                status=429,
                details={'retry_after': retry},
                headers={'Retry-After': retry},
            )
    return None


def api_movies(request):
    if request.method != 'GET':
        return api_error(
            'METHOD_NOT_ALLOWED',
            'Use GET neste endpoint.',
            status=405,
            headers={'Allow': 'GET'},
        )

    try:
        page, page_size = parse_pagination_params(request)
    except ValueError as exc:
        return api_error('VALIDATION_ERROR', str(exc), status=400)

    ordering = (request.GET.get('ordering') or '-created_at').strip()
    if ordering not in ALLOWED_MOVIE_ORDERINGS:
        return api_error(
            'VALIDATION_ERROR',
            'Parâmetro ordering inválido.',
            status=400,
            details={'allowed': sorted(ALLOWED_MOVIE_ORDERINGS)},
        )

    sessions_qs = upcoming_sessions_qs().select_related('room').order_by(
        'session_date', 'start_time'
    )
    movies_qs = Movie.objects.select_related('category').prefetch_related(
        Prefetch('sessions', queryset=sessions_qs)
    )

    q = (request.GET.get('q') or '').strip()
    if q:
        movies_qs = movies_qs.filter(
            Q(movie_name__icontains=q) | Q(sinopse__icontains=q)
        )

    categoria = (request.GET.get('categoria') or '').strip()
    if categoria:
        try:
            cat_uuid = uuid.UUID(categoria)
            movies_qs = movies_qs.filter(category__uid=cat_uuid)
        except ValueError:
            movies_qs = movies_qs.filter(category__category_name__iexact=categoria)

    raw_date = (request.GET.get('data') or '').strip()
    if raw_date:
        try:
            target_date = date.fromisoformat(raw_date)
        except ValueError:
            return api_error(
                'VALIDATION_ERROR',
                'Parâmetro data deve seguir o formato YYYY-MM-DD.',
                status=400,
            )
        movies_qs = movies_qs.filter(
            sessions__is_active=True, sessions__session_date=target_date
        ).distinct()

    movies_qs = movies_qs.order_by(ordering, 'movie_name')
    payload = paginate_queryset(
        request, movies_qs, serialize_movie, page=page, page_size=page_size
    )
    return JsonResponse(payload, status=200)


def api_session_seats(request, session_uid):
    if request.method != 'GET':
        return api_error(
            'METHOD_NOT_ALLOWED',
            'Use GET neste endpoint.',
            status=405,
            headers={'Allow': 'GET'},
        )

    session = (
        upcoming_sessions_qs()
        .select_related('movie', 'room')
        .filter(uid=session_uid)
        .first()
    )
    if not session:
        return api_error('NOT_FOUND', 'Sessão não encontrada.', status=404)

    session_key = request.session.session_key or ''
    seat_data = get_session_seat_map(session, user=request.user, session_key=session_key)

    payload = {
        'session': {
            'uid': str(session.uid),
            'movie_uid': str(session.movie_id),
            'movie_name': session.movie.movie_name,
            'session_date': session.session_date.isoformat(),
            'start_time': session.time_label,
            'effective_price': f'{session.effective_price:.2f}',
            'half_price': f'{session.half_price:.2f}',
            'room': serialize_room(session.room),
        },
        'server_time': seat_data['server_time'].isoformat(),
        'hold_ttl_seconds': seat_data['hold_ttl_seconds'],
        'my_hold_expires_at': (
            seat_data['my_hold_expires_at'].isoformat()
            if seat_data['my_hold_expires_at']
            else None
        ),
        'summary': seat_data['summary'],
        'seats': seat_data['seats'],
    }
    resp = JsonResponse(payload, status=200)
    resp['Cache-Control'] = 'no-store'
    return resp


@api_login_required
def api_session_holds(request, session_uid):
    if request.method not in ('POST', 'DELETE'):
        return api_error(
            'METHOD_NOT_ALLOWED',
            'Use POST ou DELETE neste endpoint.',
            status=405,
            headers={'Allow': 'POST, DELETE'},
        )

    rl_resp = _check_api_write_rate_limit(request)
    if rl_resp is not None:
        return rl_resp

    session = (
        Session.objects.select_related('room', 'movie')
        .filter(uid=session_uid)
        .first()
    )
    if not session:
        return api_error('NOT_FOUND', 'Sessão não encontrada.', status=404)

    if not request.session.session_key:
        request.session.save()
    session_key = request.session.session_key or ''

    if request.method == 'DELETE':
        seats_param = (request.GET.get('seats') or '').strip()
        seat_codes = [s.strip() for s in seats_param.split(',') if s.strip()] if seats_param else None
        if seat_codes is None and request.body:
            try:
                body = json.loads(request.body.decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                return api_error('VALIDATION_ERROR', 'Corpo JSON inválido.', status=400)
            if isinstance(body, dict) and 'seats' in body:
                if not isinstance(body['seats'], list):
                    return api_error('VALIDATION_ERROR', 'Campo seats deve ser uma lista.', status=400)
                seat_codes = body['seats']

        released, remaining = release_seat_holds(
            session.uid,
            user=request.user,
            session_key=session_key,
            seat_codes=seat_codes,
        )
        resp = JsonResponse(
            {
                'session_uid': str(session.uid),
                'released_seats': released,
                'remaining_seats': remaining,
            },
            status=200,
        )
        resp['Cache-Control'] = 'no-store'
        return resp

    # POST
    try:
        body = json.loads((request.body or b'{}').decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return api_error('VALIDATION_ERROR', 'Corpo JSON inválido.', status=400)

    if not isinstance(body, dict):
        return api_error('VALIDATION_ERROR', 'Payload deve ser um objeto JSON.', status=400)

    raw_seats = body.get('seats')
    raw_replace = body.get('replace_existing', True)
    if not isinstance(raw_replace, bool):
        return api_error(
            'VALIDATION_ERROR',
            'Campo replace_existing deve ser booleano (true/false).',
            status=400,
        )
    replace_existing = raw_replace

    if not isinstance(raw_seats, list) or not raw_seats:
        return api_error(
            'VALIDATION_ERROR',
            'Informe uma lista não vazia de poltronas em seats.',
            status=400,
        )
    if len(raw_seats) > 10:
        return api_error(
            'VALIDATION_ERROR',
            'É permitido reservar no máximo 10 poltronas por operação.',
            status=400,
        )

    valid_codes = session.room.valid_seat_codes
    normalized = [str(s).strip().upper() for s in raw_seats if str(s).strip()]
    invalid = [c for c in normalized if c not in valid_codes]
    if not normalized or invalid:
        return api_error(
            'VALIDATION_ERROR',
            'Um ou mais códigos de poltrona não existem nesta sala.',
            status=400,
            details={'invalid_seats': invalid},
        )

    try:
        result = acquire_seat_holds(
            session.uid,
            normalized,
            user=request.user,
            session_key=session_key,
            replace_existing=replace_existing,
        )
    except HoldLimitError as exc:
        return api_error(
            'HOLD_LIMIT_EXCEEDED',
            str(exc),
            status=409,
        )
    except SessionInactiveError as exc:
        return api_error('SESSION_INACTIVE', str(exc), status=409)
    except SeatConflictError as exc:
        return api_error(
            'SEAT_CONFLICT',
            str(exc),
            status=409,
            details={'occupied': exc.occupied, 'held_by_other': exc.held_by_other},
        )

    resp = JsonResponse(
        {
            'session_uid': str(session.uid),
            'seats': result['seats'],
            'expires_at': result['expires_at'].isoformat(),
            'ttl_seconds': result['ttl_seconds'],
        },
        status=201,
    )
    resp['Cache-Control'] = 'no-store'
    return resp


@api_login_required
def api_orders(request):
    if request.method != 'GET':
        return api_error(
            'METHOD_NOT_ALLOWED',
            'Use GET neste endpoint.',
            status=405,
            headers={'Allow': 'GET'},
        )

    try:
        page, page_size = parse_pagination_params(request)
    except ValueError as exc:
        return api_error('VALIDATION_ERROR', str(exc), status=400)

    orders_qs = Order.objects.select_related(
        'movie', 'session', 'session__room'
    ).prefetch_related('seat_reservations')

    scope = (request.GET.get('scope') or '').strip().lower()
    if scope == 'all' and request.user.is_staff:
        pass
    else:
        orders_qs = orders_qs.filter(user=request.user)

    code = (request.GET.get('code') or '').strip()
    if code:
        orders_qs = orders_qs.filter(code__iexact=code)

    method = (request.GET.get('payment_method') or '').strip()
    if method:
        orders_qs = orders_qs.filter(payment_method=method)

    session_uid = (request.GET.get('session_uid') or '').strip()
    if session_uid:
        try:
            parsed_uid = uuid.UUID(session_uid)
        except ValueError:
            return api_error(
                'VALIDATION_ERROR', 'Parâmetro session_uid inválido.', status=400
            )
        orders_qs = orders_qs.filter(session_id=parsed_uid)

    payload = paginate_queryset(
        request, orders_qs, serialize_order, page=page, page_size=page_size
    )
    resp = JsonResponse(payload, status=200)
    resp['Cache-Control'] = 'no-store'
    return resp


def api_openapi_schema(request):
    if request.method != 'GET':
        return api_error(
            'METHOD_NOT_ALLOWED',
            'Use GET neste endpoint.',
            status=405,
            headers={'Allow': 'GET'},
        )
    return JsonResponse(build_openapi_schema(request), status=200)


def api_docs_view(request):
    return render(request, 'api_docs.html')
