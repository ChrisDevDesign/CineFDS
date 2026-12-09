from collections import OrderedDict
from datetime import date, timedelta
from decimal import Decimal
from functools import wraps
import re
import uuid

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.signing import BadSignature, SignatureExpired
from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .audit import compute_diff, log_admin_action, snapshot_movie, snapshot_session
from .forms import CategoryForm, ComidaForm, MovieForm, ProfileForm, SessionForm
from .models import (
    AuditLog,
    Cart,
    CartFoodItem,
    CartItems,
    Comida,
    Coupon,
    Movie,
    MovieCategory,
    Order,
    Rating,
    Room,
    SeatReservation,
    Session,
)
from .ratelimit import get_client_ip, is_rate_limited, record_rate_hit, reset_rate_limit
from .services.reservations import (
    HoldLimitError,
    SeatConflictError,
    SessionInactiveError,
    acquire_seat_holds,
    finalize_checkout_order,
    get_hold_ttl_seconds,
    get_session_seat_map,
    release_seat_holds,
)
from .services.scheduling import (
    resolve_session,
    sync_movie_legacy_showtimes,
    upcoming_sessions_qs,
)
from .tickets import (
    build_ticket_token,
    build_ticket_validation_url,
    extract_ticket_token,
    render_ticket_qr_svg,
    verify_ticket_token,
)

SEAT_ROWS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
SEAT_COLS = list(range(1, 13))
VALID_SEAT_CODES = {f'{row}{col}' for row in SEAT_ROWS for col in SEAT_COLS}
IDEMPOTENCY_RE = re.compile(r'^[A-Za-z0-9_-]{8,64}$')


def staff_required(view_func):
    @wraps(view_func)
    @login_required(login_url='/login/')
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, 'Acesso restrito a administradores.')
            return redirect('home')
        return view_func(request, *args, **kwargs)

    return _wrapped


def _safe_next_url(request, default='home'):
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return default


def _get_open_cart(user, create=False):
    if create:
        cart, _ = Cart.objects.get_or_create(user=user, is_paid=False)
        return cart
    return Cart.objects.filter(user=user, is_paid=False).first()


def _format_date_chip(target_date, today):
    if target_date == today:
        return f'Hoje · {target_date.strftime("%d/%m")}'
    if target_date == today + timedelta(days=1):
        return f'Amanhã · {target_date.strftime("%d/%m")}'
    weekdays = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
    return f'{weekdays[target_date.weekday()]} · {target_date.strftime("%d/%m")}'


def _group_sessions_by_room(sessions):
    grouped = OrderedDict()
    for sess in sessions:
        key = sess.room_id
        if key not in grouped:
            grouped[key] = {'room': sess.room, 'sessions': []}
        grouped[key]['sessions'].append(sess)
    return list(grouped.values())


def _release_cart_holds(request, cart_obj):
    if not cart_obj:
        return
    session_ids = set(
        cart_obj.cart_items.exclude(session__isnull=True).values_list(
            'session_id', flat=True
        )
    )
    checkout_sid = request.session.get('checkout_session_uid')
    if checkout_sid:
        session_ids.add(checkout_sid)
    session_key = request.session.session_key or ''
    for sid in session_ids:
        release_seat_holds(sid, user=request.user, session_key=session_key)


def _clear_checkout_session(request):
    request.session.pop('checkout_seats', None)
    request.session.pop('checkout_session_uid', None)
    request.session.pop('checkout_idempotency_key', None)


def home(request):
    today = timezone.localdate()
    category_uid = (request.GET.get('categoria') or '').strip()
    raw_date = (request.GET.get('data') or '').strip()
    raw_format = (request.GET.get('formato') or '').strip().lower()
    valid_formats = {code for code, _ in Room.ROOM_TYPE_CHOICES}
    selected_format = raw_format if raw_format in valid_formats else ''

    # C2: Apenas sessões futuras (data/hora > agora) entram na vitrine e nos filtros
    upcoming_base = upcoming_sessions_qs()
    available_dates = list(
        upcoming_base.values_list('session_date', flat=True)
        .distinct()
        .order_by('session_date')[:7]
    )
    selected_date = None
    if raw_date:
        try:
            parsed = date.fromisoformat(raw_date)
            if parsed >= today:
                selected_date = parsed
        except ValueError:
            selected_date = None

    date_choices = [
        {
            'iso': d.isoformat(),
            'label': _format_date_chip(d, today),
            'active': selected_date == d,
        }
        for d in available_dates
    ]

    format_choices = [
        {'code': code, 'label': label, 'active': selected_format == code}
        for code, label in Room.ROOM_TYPE_CHOICES
    ]

    sessions_filter = upcoming_base.select_related('room').order_by(
        'session_date', 'start_time'
    )
    if selected_date:
        sessions_filter = sessions_filter.filter(session_date=selected_date)
    if selected_format:
        sessions_filter = sessions_filter.filter(room__room_type=selected_format)

    categories = MovieCategory.objects.annotate(movie_count=Count('movies'))
    movies_qs = Movie.objects.select_related('category').prefetch_related(
        Prefetch('sessions', queryset=sessions_filter)
    )
    active_category = None

    if category_uid:
        try:
            parsed_cat_uid = uuid.UUID(category_uid)
        except ValueError:
            parsed_cat_uid = None
        if parsed_cat_uid:
            active_category = MovieCategory.objects.filter(uid=parsed_cat_uid).first()
            if active_category:
                movies_qs = movies_qs.filter(category=active_category)

    if selected_date or selected_format:
        matching_movie_ids = sessions_filter.values_list('movie_id', flat=True).distinct()
        movies_qs = movies_qs.filter(uid__in=matching_movie_ids)

    movies = list(movies_qs)
    featured_movie = None
    if not active_category and not selected_date and not selected_format:
        featured_movie = movies[0] if movies else None
    else:
        featured_movie = (
            Movie.objects.select_related('category')
            .prefetch_related(Prefetch('sessions', queryset=sessions_filter))
            .first()
        )

    featured_room_groups = []
    if featured_movie:
        feat_sessions = list(featured_movie.sessions.all())
        if not selected_date and available_dates:
            first_day = available_dates[0]
            day_sessions = [s for s in feat_sessions if s.session_date == first_day]
            if day_sessions:
                feat_sessions = day_sessions
        featured_room_groups = _group_sessions_by_room(feat_sessions)

    for m in movies:
        m_sessions = list(m.sessions.all())
        if not selected_date and available_dates:
            first_day = available_dates[0]
            day_sessions = [s for s in m_sessions if s.session_date == first_day]
            m.display_sessions = day_sessions or m_sessions
        else:
            m.display_sessions = m_sessions

    comidas = Comida.objects.all()[:8]

    context = {
        'movies': movies,
        'featured_movie': featured_movie,
        'featured_room_groups': featured_room_groups,
        'categories': categories,
        'active_category': active_category,
        'date_choices': date_choices,
        'selected_date': selected_date,
        'format_choices': format_choices,
        'selected_format': selected_format,
        'comidas': comidas,
        'range': range(1, 6),
    }
    return render(request, 'home.html', context)


def movie_detail(request, movie_uid):
    today = timezone.localdate()
    movie = get_object_or_404(Movie.objects.select_related('category'), uid=movie_uid)
    user_rating = None
    if request.user.is_authenticated:
        rating_obj = Rating.objects.filter(user=request.user, movie=movie).first()
        if rating_obj:
            user_rating = int(rating_obj.score)

    stats = movie.ratings.aggregate(avg=Avg('score'), total=Count('uid'))
    related_movies = (
        Movie.objects.select_related('category')
        .filter(category=movie.category)
        .exclude(uid=movie.uid)[:4]
    )

    # C1/C2: Apenas sessões futuras reais (nunca cria sessão em GET nem exibe passadas)
    all_sessions = list(
        upcoming_sessions_qs(movie.sessions)
        .select_related('room')
        .order_by('session_date', 'start_time', 'room__name')
    )

    session_dates = sorted({s.session_date for s in all_sessions})
    raw_date = (request.GET.get('data') or '').strip()
    selected_date = None
    if raw_date:
        try:
            candidate = date.fromisoformat(raw_date)
            if candidate in session_dates:
                selected_date = candidate
        except ValueError:
            selected_date = None
    if selected_date is None and session_dates:
        selected_date = session_dates[0]

    day_sessions = [s for s in all_sessions if s.session_date == selected_date]
    room_groups = _group_sessions_by_room(day_sessions)
    first_session = day_sessions[0] if day_sessions else None
    first_session_uid = str(first_session.uid) if first_session else ''

    date_tabs = [
        {
            'iso': d.isoformat(),
            'label': _format_date_chip(d, today),
            'active': d == selected_date,
        }
        for d in session_dates
    ]

    unit_price = first_session.effective_price if first_session else Decimal(movie.price)
    detail_config = {
        'unitPrice': float(unit_price),
        'sessionPrices': {str(s.uid): float(s.effective_price) for s in day_sessions},
        'sessionMeta': {
            str(s.uid): {
                'room': s.room.name,
                'format': s.room.get_room_type_display(),
                'price': float(s.effective_price),
            }
            for s in day_sessions
        },
    }

    context = {
        'movie': movie,
        'formatted_duration': movie.get_duration_display,
        'user_rating': user_rating,
        'community_avg': round(stats['avg'], 1) if stats['avg'] else None,
        'community_count': stats['total'] or 0,
        'related_movies': related_movies,
        'date_tabs': date_tabs,
        'selected_date': selected_date,
        'room_groups': room_groups,
        'first_session': first_session,
        'first_session_uid': first_session_uid,
        'unit_price': unit_price,
        'half_unit_price': (unit_price * Decimal('0.5')).quantize(Decimal('0.01')),
        'club_unit_price': (unit_price * Decimal('0.8')).quantize(Decimal('0.01')),
        'detail_config': detail_config,
        'range': range(1, 6),
    }
    return render(request, 'movie_detail.html', context)


@login_required(login_url='/login/')
def rate_movie(request, movie_uid):
    movie = get_object_or_404(Movie, uid=movie_uid)
    if request.method == 'POST':
        try:
            score = int(request.POST.get('score', 0))
        except (TypeError, ValueError):
            score = 0
        if 1 <= score <= 5:
            Rating.objects.update_or_create(
                user=request.user, movie=movie, defaults={'score': score}
            )
            avg = movie.ratings.aggregate(avg=Avg('score'))['avg']
            if avg is not None:
                movie.rating = max(1, min(5, round(avg)))
                movie.save(update_fields=['rating'])
            messages.success(request, f'Sua avaliação ({score}/5) foi registrada.')
        else:
            messages.error(request, 'Escolha uma nota entre 1 e 5 estrelas.')
    return redirect('movie_detail', movie_uid=movie.uid)


def search_movies(request):
    query = (request.GET.get('q') or '').strip()
    sessions_qs = upcoming_sessions_qs().select_related('room')
    qs = Movie.objects.select_related('category').prefetch_related(
        Prefetch('sessions', queryset=sessions_qs)
    )
    if query:
        movies = qs.filter(movie_name__icontains=query)
    else:
        movies = qs.all()
    return render(
        request,
        'search_results.html',
        {'movies': movies, 'query': query, 'range': range(1, 6)},
    )


def login_page(request):
    if request.user.is_authenticated:
        return redirect('home')

    next_url = request.GET.get('next', '')
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        post_next = request.POST.get('next', '')
        client_ip = get_client_ip(request)
        user_key = f'{client_ip}:{username.lower()}'

        # A3: checa teto de falhas por IP e por IP+usuário (logins válidos não consomem bucket!)
        ip_blocked, ip_retry = is_rate_limited('login_ip', client_ip, 20, 300)
        user_blocked, user_retry = is_rate_limited('login_fail', user_key, 5, 300)

        if ip_blocked or user_blocked:
            retry_after = max(ip_retry, user_retry, 1)
            messages.error(
                request,
                f'Muitas tentativas de acesso. Aguarde {retry_after}s para tentar novamente.',
            )
            resp = render(
                request,
                'login.html',
                {
                    'next': post_next,
                    'username_value': username,
                    'retry_after': retry_after,
                    'rate_limit_config': {'retryAfter': retry_after},
                },
                status=429,
            )
            resp['Retry-After'] = str(retry_after)
            return resp

        if not username or not password:
            messages.error(request, 'Informe usuário e senha para entrar.')
            return render(
                request, 'login.html', {'next': post_next, 'username_value': username}
            )

        user_obj = authenticate(request, username=username, password=password)
        if user_obj is not None:
            reset_rate_limit('login_fail', user_key, 300)
            login(request, user_obj)
            messages.success(request, f'Bem-vindo de volta, {user_obj.username}.')
            return redirect(_safe_next_url(request))

        record_rate_hit('login_ip', client_ip, 20, 300)
        record_rate_hit('login_fail', user_key, 5, 300)
        messages.error(request, 'Usuário ou senha incorretos.')
        return render(
            request,
            'login.html',
            {'next': post_next, 'username_value': username},
        )

    return render(request, 'login.html', {'next': next_url})


def register_page(request):
    if request.user.is_authenticated:
        return redirect('home')

    next_url = request.GET.get('next', '')
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        email = (request.POST.get('email') or '').strip()
        password = request.POST.get('password') or ''
        password_confirm = request.POST.get('password_confirm')
        post_next = request.POST.get('next', '')

        client_ip = get_client_ip(request)
        blocked, retry_after = record_rate_hit('register_ip', client_ip, 5, 900)
        if blocked:
            messages.error(
                request,
                f'Muitas tentativas de cadastro. Aguarde {retry_after}s para tentar novamente.',
            )
            resp = render(
                request,
                'register.html',
                {
                    'next': post_next,
                    'username_value': username,
                    'email_value': email,
                    'retry_after': retry_after,
                },
                status=429,
            )
            resp['Retry-After'] = str(retry_after)
            return resp

        if not username or not password:
            messages.error(request, 'Preencha nome de usuário e senha.')
            return render(
                request,
                'register.html',
                {'next': post_next, 'username_value': username, 'email_value': email},
            )

        if password_confirm is not None and password != password_confirm:
            messages.error(request, 'As senhas informadas não coincidem.')
            return render(
                request,
                'register.html',
                {'next': post_next, 'username_value': username, 'email_value': email},
            )

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, 'Este nome de usuário já está em uso.')
            return render(
                request,
                'register.html',
                {'next': post_next, 'username_value': username, 'email_value': email},
            )

        try:
            validate_password(password)
        except ValidationError as exc:
            for err in exc.messages:
                messages.error(request, err)
            return render(
                request,
                'register.html',
                {'next': post_next, 'username_value': username, 'email_value': email},
            )

        user_obj = User.objects.create_user(
            username=username, email=email, password=password
        )
        login(request, user_obj)
        messages.success(request, 'Conta criada com sucesso.')
        return redirect(_safe_next_url(request))

    return render(request, 'register.html', {'next': next_url})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        cart_obj = _get_open_cart(request.user, create=False)
        _release_cart_holds(request, cart_obj)
    logout(request)
    messages.info(request, 'Você saiu da sua conta.')
    return redirect('home')


@login_required(login_url='/login/')
@require_POST
def add_cart(request, movie_uid):
    movie_obj = get_object_or_404(Movie, uid=movie_uid)
    cart_obj = _get_open_cart(request.user, create=True)

    raw_session_uid = (
        request.POST.get('session_uid') or request.POST.get('session_id') or ''
    ).strip()
    raw_showtime = (request.POST.get('showtime') or '').strip()

    # C1/C2: Nunca cria sessões nem salas por ação de cliente; exige sessão existente e futura
    session_obj = resolve_session(
        movie_obj,
        session_uid=raw_session_uid or None,
        showtime_str=raw_showtime or None,
        ensure=False,
        allow_past=False,
    )
    if session_obj is None:
        messages.error(
            request,
            'Sessão indisponível ou já encerrada. Escolha um horário disponível.',
        )
        return redirect('movie_detail', movie_uid=movie_obj.uid)

    requested_showtime = session_obj.time_label

    existing_items = list(cart_obj.cart_items.select_related('movie', 'session').all())
    switched = False
    if existing_items:
        first = existing_items[0]
        if first.movie_id != movie_obj.uid:
            switched = True
        elif session_obj and first.session_id and first.session_id != session_obj.uid:
            switched = True
        elif not session_obj and first.showtime != requested_showtime:
            switched = True

    if switched:
        _release_cart_holds(request, cart_obj)
        cart_obj.cart_items.all().delete()
        cart_obj.food_items.all().delete()
        _clear_checkout_session(request)
        messages.info(
            request,
            f'Carrinho atualizado para "{movie_obj.movie_name}" ({requested_showtime}).',
        )

    if request.method == 'POST' and (
        'inteira_qty' in request.POST
        or 'meia_qty' in request.POST
        or 'clube_qty' in request.POST
    ):
        try:
            inteira_qty = max(0, min(10, int(request.POST.get('inteira_qty', 0))))
            meia_qty = max(0, min(10, int(request.POST.get('meia_qty', 0))))
            clube_qty = max(0, min(10, int(request.POST.get('clube_qty', 0))))
        except (TypeError, ValueError):
            inteira_qty, meia_qty, clube_qty = 1, 0, 0

        if inteira_qty + meia_qty + clube_qty == 0:
            messages.error(request, 'Selecione pelo menos um ingresso.')
            return redirect('movie_detail', movie_uid=movie_obj.uid)

        if inteira_qty + meia_qty + clube_qty > 10:
            messages.error(request, 'Você pode selecionar no máximo 10 ingressos por compra.')
            return redirect('movie_detail', movie_uid=movie_obj.uid)

        for ticket_type, qty in [
            (CartItems.TICKET_INTEIRA, inteira_qty),
            (CartItems.TICKET_MEIA, meia_qty),
            (CartItems.TICKET_CLUBE, clube_qty),
        ]:
            if qty > 0:
                item, created = CartItems.objects.get_or_create(
                    cart=cart_obj,
                    movie=movie_obj,
                    session=session_obj,
                    ticket_type=ticket_type,
                    showtime=requested_showtime,
                    defaults={'quantity': qty},
                )
                if not created:
                    item.quantity = min(10, item.quantity + qty)
                    item.save(update_fields=['quantity'])

        _clear_checkout_session(request)
        messages.success(
            request,
            f'Ingressos de "{movie_obj.movie_name}" adicionados ao carrinho.',
        )
        return redirect('cart')

    ticket_type = request.POST.get('ticket_type', CartItems.TICKET_INTEIRA)
    if ticket_type not in (
        CartItems.TICKET_INTEIRA,
        CartItems.TICKET_MEIA,
        CartItems.TICKET_CLUBE,
    ):
        ticket_type = CartItems.TICKET_INTEIRA

    item, created = CartItems.objects.get_or_create(
        cart=cart_obj,
        movie=movie_obj,
        session=session_obj,
        ticket_type=ticket_type,
        showtime=requested_showtime,
        defaults={'quantity': 1},
    )
    if not created:
        item.quantity = min(10, item.quantity + 1)
        item.save(update_fields=['quantity'])

    _clear_checkout_session(request)
    messages.success(
        request,
        f'"{movie_obj.movie_name}" ({requested_showtime}) adicionado ao carrinho.',
    )
    return redirect('cart')


@login_required(login_url='/login/')
def cart(request):
    cart_obj = _get_open_cart(request.user, create=False)
    items = (
        list(
            cart_obj.cart_items.select_related(
                'movie', 'movie__category', 'session', 'session__room'
            ).all()
        )
        if cart_obj
        else []
    )
    food_items = (
        list(cart_obj.food_items.select_related('comida').all()) if cart_obj else []
    )
    primary_movie = items[0].movie if items else None
    current_session = items[0].session if items else None
    current_showtime = items[0].showtime if items else ''
    available_sessions = (
        list(
            upcoming_sessions_qs(primary_movie.sessions)
            .select_related('room')
            .order_by('session_date', 'start_time')
        )
        if primary_movie
        else []
    )
    applied_coupon = cart_obj.coupon if (cart_obj and cart_obj.coupon_id) else None
    subtotal_before_discount = (
        cart_obj.subtotal_before_discount if cart_obj else Decimal('0.00')
    )
    discount_amount = cart_obj.discount_amount if cart_obj else Decimal('0.00')

    context = {
        'carts': cart_obj,
        'items': items,
        'food_items': food_items,
        'primary_movie': primary_movie,
        'current_session': current_session,
        'current_showtime': current_showtime,
        'available_sessions': available_sessions,
        'total_tickets': cart_obj.total_tickets if cart_obj else 0,
        'tickets_subtotal': cart_obj.tickets_subtotal if cart_obj else Decimal('0.00'),
        'foods_subtotal': cart_obj.foods_subtotal if cart_obj else Decimal('0.00'),
        'subtotal_before_discount': subtotal_before_discount,
        'discount_amount': discount_amount,
        'applied_coupon': applied_coupon,
        'total_price': cart_obj.total_price if cart_obj else Decimal('0.00'),
    }
    return render(request, 'cart.html', context)


@login_required(login_url='/login/')
@require_POST
def apply_coupon(request):
    cart_obj = _get_open_cart(request.user, create=False)
    if not cart_obj or not cart_obj.cart_items.exists():
        messages.error(request, 'Adicione ingressos antes de aplicar um cupom.')
        return redirect('cart')

    action = (request.POST.get('action') or 'apply').strip()
    if action == 'remove':
        cart_obj.coupon = None
        cart_obj.save(update_fields=['coupon'])
        _clear_checkout_session(request)
        messages.info(request, 'Cupom removido do carrinho.')
        return redirect('cart')

    raw_code = (request.POST.get('coupon_code') or '').strip().upper()
    if not raw_code:
        messages.error(request, 'Informe o código do cupom.')
        return redirect('cart')

    coupon = Coupon.objects.filter(code__iexact=raw_code).first()
    if not coupon:
        messages.error(request, f'Cupom "{raw_code}" não encontrado.')
        return redirect('cart')

    ok, reason = coupon.validate_for_subtotal(cart_obj.subtotal_before_discount)
    if not ok:
        messages.error(request, reason)
        return redirect('cart')

    cart_obj.coupon = coupon
    cart_obj.save(update_fields=['coupon'])
    _clear_checkout_session(request)
    messages.success(
        request,
        f'Cupom {coupon.code} aplicado ({coupon.description or "desconto ativo"}).',
    )
    return redirect('cart')


@login_required(login_url='/login/')
@require_POST
def update_cart_item(request, cart_item_uid):
    cart_item = get_object_or_404(
        CartItems,
        uid=cart_item_uid,
        cart__user=request.user,
        cart__is_paid=False,
    )

    action = request.POST.get('action', '')
    if action == 'inc':
        cart_item.quantity = min(10, cart_item.quantity + 1)
    elif action == 'dec':
        if cart_item.quantity <= 1:
            cart_obj = cart_item.cart
            cart_item.delete()
            if not cart_obj.cart_items.exists():
                _release_cart_holds(request, cart_obj)
            _clear_checkout_session(request)
            messages.info(request, 'Item removido do carrinho.')
            return redirect('cart')
        cart_item.quantity -= 1
    elif action == 'set_type':
        new_type = request.POST.get('ticket_type', '')
        if new_type in (
            CartItems.TICKET_INTEIRA,
            CartItems.TICKET_MEIA,
            CartItems.TICKET_CLUBE,
        ):
            existing = (
                CartItems.objects.filter(
                    cart=cart_item.cart,
                    movie=cart_item.movie,
                    session=cart_item.session,
                    showtime=cart_item.showtime,
                    ticket_type=new_type,
                )
                .exclude(uid=cart_item.uid)
                .first()
            )
            if existing:
                existing.quantity = min(10, existing.quantity + cart_item.quantity)
                existing.save(update_fields=['quantity'])
                cart_item.delete()
                _clear_checkout_session(request)
                return redirect('cart')
            cart_item.ticket_type = new_type
    elif action == 'set_showtime':
        new_session_uid = (request.POST.get('session_uid') or '').strip()
        new_showtime = (request.POST.get('showtime') or '').strip()
        new_sess = resolve_session(
            cart_item.movie,
            session_uid=new_session_uid or None,
            showtime_str=new_showtime or None,
            ensure=False,
            allow_past=False,
        )
        if new_sess:
            _release_cart_holds(request, cart_item.cart)
            cart_item.cart.cart_items.filter(movie=cart_item.movie).update(
                session=new_sess, showtime=new_sess.time_label
            )
            _clear_checkout_session(request)
            messages.success(
                request,
                f'Sessão atualizada para {new_sess.date_label} às {new_sess.time_label} ({new_sess.room.name}).',
            )
            return redirect('cart')
        messages.error(request, 'Sessão selecionada indisponível ou já encerrada.')
        return redirect('cart')

    cart_item.save()
    _clear_checkout_session(request)
    return redirect('cart')


@login_required(login_url='/login/')
@require_POST
def remove_cart_item(request, cart_item_uid):
    cart_item = get_object_or_404(
        CartItems,
        uid=cart_item_uid,
        cart__user=request.user,
        cart__is_paid=False,
    )
    cart_obj = cart_item.cart
    cart_item.delete()
    if not cart_obj.cart_items.exists():
        _release_cart_holds(request, cart_obj)
    _clear_checkout_session(request)
    messages.info(request, 'Item removido do carrinho.')
    return redirect('cart')


@login_required(login_url='/login/')
def escolha_acento(request):
    cart_obj = _get_open_cart(request.user, create=False)
    if not cart_obj or not cart_obj.cart_items.exists():
        messages.error(
            request,
            'Adicione pelo menos um ingresso ao carrinho antes de escolher os assentos.',
        )
        return redirect('cart')

    items = list(
        cart_obj.cart_items.select_related('movie', 'session', 'session__room').all()
    )
    primary_movie = items[0].movie
    session_obj = items[0].session
    showtime = items[0].showtime or (
        primary_movie.showtimes[0] if primary_movie.showtimes else 'Sessão única'
    )
    if session_obj is None:
        session_obj = resolve_session(
            primary_movie, showtime_str=showtime, ensure=False, allow_past=False
        )
        if session_obj:
            cart_obj.cart_items.filter(movie=primary_movie).update(
                session=session_obj, showtime=session_obj.time_label
            )
            showtime = session_obj.time_label

    if session_obj is None or not session_obj.is_active or not session_obj.is_upcoming:
        messages.error(
            request,
            'A sessão escolhida não está mais disponível. Selecione um novo horário.',
        )
        return redirect('cart')

    total_tickets = cart_obj.total_tickets
    if not request.session.session_key:
        request.session.save()
    session_key = request.session.session_key or ''

    if session_obj:
        room = session_obj.room
        rows = room.seat_rows
        cols = room.seat_cols
        aisle_after = room.aisle_after_col
        valid_codes = room.valid_seat_codes
        seat_data = get_session_seat_map(
            session_obj, user=request.user, session_key=session_key
        )
        occupied_seats = seat_data['occupied_codes']
        locked_seats = seat_data['held_by_other_codes']
        my_held_seats = seat_data['held_by_me_codes']
        my_hold_expires_at = seat_data['my_hold_expires_at']
        server_time = seat_data['server_time']
    else:
        room = None
        rows = SEAT_ROWS
        cols = SEAT_COLS
        aisle_after = 6
        valid_codes = VALID_SEAT_CODES
        occupied_seats = set(
            SeatReservation.objects.filter(
                movie=primary_movie, showtime=showtime
            ).values_list('seat_code', flat=True)
        )
        locked_seats = set()
        my_held_seats = []
        my_hold_expires_at = None
        server_time = timezone.now()

    comidas = list(Comida.objects.all())
    existing_food_map = {
        fi.comida_id: fi.quantity for fi in cart_obj.food_items.all()
    }

    if request.method == 'POST':
        raw_seats = request.POST.get('selected_seats', '')
        chosen_seats = list(
            dict.fromkeys(
                s.strip().upper() for s in raw_seats.split(',') if s.strip()
            )
        )

        invalid = [s for s in chosen_seats if s not in valid_codes]
        if invalid:
            messages.error(request, 'Um ou mais assentos selecionados são inválidos.')
        elif len(chosen_seats) != total_tickets:
            messages.error(
                request,
                f'Selecione exatamente {total_tickets} '
                f'{"assento" if total_tickets == 1 else "assentos"} para continuar.',
            )
        else:
            hold_ok = True
            if session_obj:
                try:
                    acquire_seat_holds(
                        session_obj.uid,
                        chosen_seats,
                        user=request.user,
                        session_key=session_key,
                        replace_existing=True,
                    )
                except (SeatConflictError, SessionInactiveError, HoldLimitError) as exc:
                    messages.error(request, str(exc))
                    hold_ok = False
            elif any(s in occupied_seats for s in chosen_seats):
                messages.error(
                    request,
                    'Um dos assentos escolhidos já foi reservado. Escolha outra poltrona.',
                )
                hold_ok = False

            if hold_ok:
                cart_obj.food_items.all().delete()
                for comida in comidas:
                    raw_qty = request.POST.get(f'comida_{comida.id}', '0')
                    try:
                        qty = max(0, min(20, int(raw_qty)))
                    except (TypeError, ValueError):
                        qty = 0
                    if qty > 0:
                        CartFoodItem.objects.create(
                            cart=cart_obj, comida=comida, quantity=qty
                        )

                request.session['checkout_seats'] = chosen_seats
                if session_obj:
                    request.session['checkout_session_uid'] = str(session_obj.uid)
                request.session['checkout_idempotency_key'] = str(uuid.uuid4())
                return redirect('payment')

    preselected = request.session.get('checkout_seats') or my_held_seats
    selected_seats = [
        s
        for s in preselected
        if s in valid_codes and s not in occupied_seats and s not in locked_seats
    ][:total_tickets]

    seat_grid = []
    for row in rows:
        row_seats = []
        for col in cols:
            code = f'{row}{col}'
            if code in occupied_seats:
                state = 'occupied'
            elif code in locked_seats:
                state = 'locked'
            elif code in selected_seats:
                state = 'selected'
            else:
                state = 'available'
            row_seats.append(
                {
                    'code': code,
                    'col': col,
                    'state': state,
                    'occupied': state == 'occupied',
                    'locked': state == 'locked',
                    'selected': state == 'selected',
                }
            )
        seat_grid.append({'label': row, 'seats': row_seats})

    comidas_with_qty = [
        {'comida': c, 'qty': existing_food_map.get(c.id, 0)} for c in comidas
    ]

    seat_map_config = {
        'maxSeats': total_tickets,
        'ticketsSubtotal': float(cart_obj.tickets_subtotal),
        'sessionUid': str(session_obj.uid) if session_obj else '',
        'seatsApiUrl': reverse('api_session_seats', args=[session_obj.uid]) if session_obj else '',
        'holdsApiUrl': reverse('api_session_holds', args=[session_obj.uid]) if session_obj else '',
        'serverTime': server_time.isoformat(),
        'holdExpiresAt': my_hold_expires_at.isoformat() if my_hold_expires_at else None,
        'holdTtlSeconds': get_hold_ttl_seconds(),
        'pollIntervalMs': 6000,
    }

    context = {
        'movie': primary_movie,
        'session_obj': session_obj,
        'room': room,
        'aisle_after_col': aisle_after,
        'showtime': showtime,
        'items': items,
        'total_tickets': total_tickets,
        'tickets_subtotal': cart_obj.tickets_subtotal,
        'discount_amount': cart_obj.discount_amount,
        'applied_coupon': cart_obj.coupon if cart_obj.coupon_id else None,
        'seat_grid': seat_grid,
        'selected_seats': selected_seats,
        'comidas_with_qty': comidas_with_qty,
        'comida_categories': Comida.CATEGORY_CHOICES,
        'comidas': comidas,
        'seat_map_config': seat_map_config,
        'my_hold_expires_at': my_hold_expires_at,
    }
    return render(request, 'escolha_acento.html', context)


@login_required(login_url='/login/')
def payment(request):
    # 1) Checagem idempotente ANTES de validar carrinho aberto (protege F5 / duplo clique)
    submitted_key = ''
    if request.method == 'POST':
        submitted_key = (
            request.POST.get('idempotency_key')
            or request.headers.get('Idempotency-Key')
            or ''
        ).strip()
        if submitted_key and IDEMPOTENCY_RE.match(submitted_key):
            existing = Order.objects.filter(
                idempotency_key=submitted_key, user=request.user
            ).first()
            if existing:
                return redirect('order_ticket', order_code=existing.code)
            if Order.objects.filter(idempotency_key=submitted_key).exists():
                messages.error(request, 'Chave de pagamento inválida. Tente novamente.')
                return redirect('cart')

    cart_obj = _get_open_cart(request.user, create=False)
    if not cart_obj or not cart_obj.cart_items.exists():
        messages.error(request, 'Seu carrinho está vazio.')
        return redirect('cart')

    items = list(
        cart_obj.cart_items.select_related('movie', 'session', 'session__room').all()
    )
    food_items = list(cart_obj.food_items.select_related('comida').all())
    primary_movie = items[0].movie
    session_obj = items[0].session
    showtime = items[0].showtime or (
        primary_movie.showtimes[0] if primary_movie.showtimes else 'Sessão única'
    )
    total_tickets = cart_obj.total_tickets
    selected_seats = request.session.get('checkout_seats', [])

    if len(selected_seats) != total_tickets:
        messages.error(
            request, 'Escolha seus assentos antes de prosseguir para o pagamento.'
        )
        return redirect('escolha_acento')

    idempotency_key = request.session.get('checkout_idempotency_key')
    if not idempotency_key:
        idempotency_key = str(uuid.uuid4())
        request.session['checkout_idempotency_key'] = idempotency_key

    form_data = {
        'payment_method': 'pix',
        'nome': request.user.get_full_name() or request.user.username,
        'cpf': '',
        'numero_cartao': '',
        'endereco': '',
    }

    if request.method == 'POST':
        payment_method = request.POST.get('payment_method', 'pix')
        nome = (request.POST.get('nome') or '').strip()
        cpf = (request.POST.get('cpf') or '').strip()
        numero_cartao = (request.POST.get('numero_cartao') or '').strip()
        endereco = (request.POST.get('endereco') or '').strip()

        form_data = {
            'payment_method': payment_method,
            'nome': nome,
            'cpf': cpf,
            'numero_cartao': '',  # Nunca devolve número de cartão em texto aberto no HTML
            'endereco': endereco,
        }

        errors = []
        if payment_method not in ('pix', 'cartao', 'boleto'):
            errors.append('Escolha uma forma de pagamento válida.')
        if len(nome) < 3:
            errors.append('Informe o nome completo do titular.')

        cpf_digits = re.sub(r'\D', '', cpf)
        if payment_method in ('boleto', 'cartao') and len(cpf_digits) != 11:
            errors.append('Informe um CPF com 11 dígitos.')

        card_digits = re.sub(r'\D', '', numero_cartao)
        if payment_method == 'cartao' and len(card_digits) < 13:
            errors.append('Informe um número de cartão válido (mínimo 13 dígitos).')

        if payment_method == 'cartao' and len(endereco) < 5:
            errors.append('Informe o endereço de cobrança.')

        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            effective_key = (
                submitted_key
                if (submitted_key and IDEMPOTENCY_RE.match(submitted_key))
                else idempotency_key
            )
            try:
                order, created = finalize_checkout_order(
                    cart_obj=cart_obj,
                    user=request.user,
                    session_obj=session_obj,
                    movie=primary_movie,
                    showtime=showtime,
                    selected_seats=selected_seats,
                    items=items,
                    food_items=food_items,
                    payment_method=payment_method,
                    payer_name=nome,
                    payer_document=cpf_digits[-4:] if cpf_digits else '',
                    idempotency_key=effective_key,
                    session_key=request.session.session_key or '',
                )
                _clear_checkout_session(request)
                request.session['last_order_code'] = order.code
                if created:
                    messages.success(
                        request, 'Pagamento confirmado. Seu ingresso está pronto.'
                    )
                return redirect('order_ticket', order_code=order.code)
            except SessionInactiveError as exc:
                messages.error(request, str(exc))
                return redirect('cart')
            except SeatConflictError as exc:
                messages.error(request, str(exc))
                return redirect('escolha_acento')

    hold_expires_at = None
    if session_obj:
        seat_data = get_session_seat_map(
            session_obj,
            user=request.user,
            session_key=request.session.session_key or '',
        )
        hold_expires_at = seat_data['my_hold_expires_at']

    payment_config = {
        'sessionUid': str(session_obj.uid) if session_obj else '',
        'holdsApiUrl': reverse('api_session_holds', args=[session_obj.uid]) if session_obj else '',
        'selectedSeats': selected_seats,
        'serverTime': timezone.now().isoformat(),
        'holdExpiresAt': hold_expires_at.isoformat() if hold_expires_at else None,
        'holdTtlSeconds': get_hold_ttl_seconds(),
        'seatsUrl': reverse('escolha_acento'),
        'cartUrl': reverse('cart'),
    }

    context = {
        'movie': primary_movie,
        'session_obj': session_obj,
        'showtime': showtime,
        'items': items,
        'food_items': food_items,
        'selected_seats': selected_seats,
        'tickets_subtotal': cart_obj.tickets_subtotal,
        'foods_subtotal': cart_obj.foods_subtotal,
        'subtotal_before_discount': cart_obj.subtotal_before_discount,
        'discount_amount': cart_obj.discount_amount,
        'applied_coupon': cart_obj.coupon if cart_obj.coupon_id else None,
        'total_price': cart_obj.total_price,
        'form_data': form_data,
        'idempotency_key': idempotency_key,
        'hold_expires_at': hold_expires_at,
        'payment_config': payment_config,
    }
    return render(request, 'payment.html', context)


def _render_order_ticket(request, order):
    validation_url = build_ticket_validation_url(request, order)
    ticket_qr_svg = render_ticket_qr_svg(validation_url)
    ticket_token = build_ticket_token(order)
    return render(
        request,
        'pag_fim.html',
        {
            'order': order,
            'ticket_qr_svg': ticket_qr_svg,
            'ticket_token': ticket_token,
            'validation_url': validation_url,
        },
    )


@login_required(login_url='/login/')
def order_ticket(request, order_code):
    order = get_object_or_404(
        Order.objects.select_related('movie', 'movie__category', 'session', 'session__room'),
        code=order_code,
        user=request.user,
    )
    return _render_order_ticket(request, order)


@login_required(login_url='/login/')
def pag_fim(request):
    last_code = request.session.get('last_order_code')
    order = None
    if last_code:
        order = (
            Order.objects.select_related('movie', 'session', 'session__room')
            .filter(code=last_code, user=request.user)
            .first()
        )
    if not order:
        order = (
            Order.objects.select_related('movie', 'session', 'session__room')
            .filter(user=request.user)
            .first()
        )
    if not order:
        messages.info(request, 'Você ainda não possui ingressos emitidos.')
        return redirect('home')
    return _render_order_ticket(request, order)


@login_required(login_url='/login/')
def payment_success(request):
    return redirect('pag_fim')


@login_required(login_url='/login/')
def usuario(request):
    orders = Order.objects.filter(user=request.user).select_related(
        'movie', 'session', 'session__room'
    )
    if request.method == 'POST':
        form = ProfileForm(request.POST, user=request.user)
        if form.is_valid():
            user = request.user
            user.username = form.cleaned_data['username']
            user.email = form.cleaned_data['email']
            new_password = form.cleaned_data['password']
            if new_password:
                user.set_password(new_password)
            user.save()
            if new_password:
                update_session_auth_hash(request, user)
            messages.success(request, 'Dados da conta atualizados com sucesso.')
            return redirect('usuario')
    else:
        form = ProfileForm(
            initial={'username': request.user.username, 'email': request.user.email},
            user=request.user,
        )

    return render(request, 'usuario.html', {'form': form, 'orders': orders})


# ==============================================================================
# Portaria e Painel Administrativo (restrito a staff)
# ==============================================================================


@staff_required
def validar_ingresso(request, token=None):
    raw_input = (
        token
        or request.POST.get('token')
        or request.GET.get('token')
        or ''
    ).strip()
    extracted = extract_ticket_token(raw_input)

    result_status = None  # 'ready' | 'valid' | 'replay' | 'invalid'
    result_message = ''
    order = None
    http_status = 200

    if request.method == 'POST' and request.POST.get('action') == 'checkin':
        if not extracted:
            result_status = 'invalid'
            result_message = 'Informe o token ou URL do QR Code para validar.'
            http_status = 400
        else:
            try:
                code, uid_prefix = verify_ticket_token(extracted)
            except (BadSignature, SignatureExpired):
                result_status = 'invalid'
                result_message = 'Ingresso inválido ou assinatura criptográfica adulterada.'
                http_status = 400
                log_admin_action(
                    request,
                    action='ticket_checkin_invalid',
                    entity_type='Order',
                    entity_id='',
                    entity_label=extracted[:40],
                    changes={'reason': 'bad_signature'},
                )
            else:
                order = (
                    Order.objects.select_related('movie', 'session', 'session__room', 'checked_in_by')
                    .filter(code=code)
                    .first()
                )
                if not order or not order.uid.hex.startswith(uid_prefix):
                    result_status = 'invalid'
                    result_message = 'Ingresso não encontrado ou identificador divergente.'
                    http_status = 404
                    order = None
                    log_admin_action(
                        request,
                        action='ticket_checkin_invalid',
                        entity_type='Order',
                        entity_id=code,
                        entity_label=code,
                        changes={'reason': 'order_not_found_or_uid_mismatch'},
                    )
                else:
                    order_expired = (
                        order.session_date_snapshot is not None
                        and order.session_date_snapshot < timezone.localdate() - timedelta(days=1)
                    )
                    session_cancelled = order.session is not None and not order.session.is_active
                    if session_cancelled or order_expired:
                        result_status = 'invalid'
                        result_message = (
                            'A sessão deste ingresso foi cancelada.'
                            if session_cancelled
                            else 'Ingresso expirado (sessão de data anterior).'
                        )
                        http_status = 400
                        log_admin_action(
                            request,
                            action='ticket_checkin_invalid',
                            entity_type='Order',
                            entity_id=order.code,
                            entity_label=f'{order.code} ({order.movie_name_snapshot})',
                            changes={
                                'reason': 'session_cancelled' if session_cancelled else 'session_expired',
                                'session_date': (
                                    order.session_date_snapshot.isoformat()
                                    if order.session_date_snapshot
                                    else None
                                ),
                            },
                        )
                    else:
                        now = timezone.now()
                        with transaction.atomic():
                            updated = Order.objects.filter(
                                pk=order.pk, checked_in_at__isnull=True
                            ).update(checked_in_at=now, checked_in_by=request.user)

                            order.refresh_from_db()
                            if updated == 1:
                                result_status = 'valid'
                                result_message = 'Entrada liberada e registrada com sucesso.'
                                http_status = 200
                                log_admin_action(
                                    request,
                                    action='ticket_checkin',
                                    entity_type='Order',
                                    entity_id=order.code,
                                    entity_label=f'{order.code} ({order.movie_name_snapshot})',
                                    changes={
                                        'seats': order.seats_summary,
                                        'showtime': order.showtime,
                                        'checked_in_at': order.checked_in_at.isoformat(),
                                    },
                                )
                            else:
                                result_status = 'replay'
                                result_message = 'Este ingresso já foi utilizado anteriormente.'
                                http_status = 409
                                log_admin_action(
                                    request,
                                    action='ticket_checkin_replay',
                                    entity_type='Order',
                                    entity_id=order.code,
                                    entity_label=f'{order.code} ({order.movie_name_snapshot})',
                                    changes={
                                        'original_checked_in_at': (
                                            order.checked_in_at.isoformat()
                                            if order.checked_in_at
                                            else None
                                        ),
                                        'original_operator': (
                                            order.checked_in_by.username
                                            if order.checked_in_by
                                            else ''
                                        ),
                                    },
                                )
    elif extracted:
        # GET somente leitura (nunca muta estado!)
        try:
            code, uid_prefix = verify_ticket_token(extracted)
        except (BadSignature, SignatureExpired):
            result_status = 'invalid'
            result_message = 'Ingresso inválido ou assinatura criptográfica adulterada.'
            http_status = 400
        else:
            order = (
                Order.objects.select_related('movie', 'session', 'session__room', 'checked_in_by')
                .filter(code=code)
                .first()
            )
            if not order or not order.uid.hex.startswith(uid_prefix):
                result_status = 'invalid'
                result_message = 'Ingresso não encontrado.'
                http_status = 404
                order = None
            elif order.session is not None and not order.session.is_active:
                result_status = 'invalid'
                result_message = 'A sessão deste ingresso foi cancelada.'
                http_status = 400
            elif (
                order.session_date_snapshot is not None
                and order.session_date_snapshot < timezone.localdate() - timedelta(days=1)
            ):
                result_status = 'invalid'
                result_message = 'Ingresso expirado (sessão de data anterior).'
                http_status = 400
            elif order.is_checked_in:
                result_status = 'replay'
                result_message = 'Este ingresso já foi utilizado anteriormente.'
            else:
                result_status = 'ready'
                result_message = 'Assinatura válida. Confirme a entrada do espectador abaixo.'

    return render(
        request,
        'validar_ingresso.html',
        {
            'token_value': extracted,
            'result_status': result_status,
            'result_message': result_message,
            'order': order,
        },
        status=http_status,
    )


@staff_required
def pagina_adm(request):
    context = {
        'movies_count': Movie.objects.count(),
        'categories_count': MovieCategory.objects.count(),
        'sessions_count': Session.objects.filter(is_active=True).count(),
        'comidas_count': Comida.objects.count(),
        'orders_count': Order.objects.count(),
        'recent_movies': Movie.objects.select_related('category').prefetch_related('sessions')[:6],
        'recent_orders': Order.objects.select_related('user', 'session', 'session__room')[:6],
    }
    return render(request, 'pagina_adm.html', context)


@staff_required
def gerenciar_sessoes(request):
    sessions = (
        Session.objects.select_related('movie', 'room')
        .filter(is_active=True)
        .order_by('session_date', 'start_time', 'room__name')
    )
    rooms = Room.objects.all()

    if request.method == 'POST':
        form = SessionForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                sess = form.save()
                log_admin_action(
                    request,
                    action='create',
                    entity_type='Session',
                    entity_id=sess.uid,
                    entity_label=str(sess),
                    changes=snapshot_session(sess),
                )
            messages.success(request, f'Sessão cadastrada: {sess}.')
            return redirect('gerenciar_sessoes')
    else:
        form = SessionForm(initial={'session_date': timezone.localdate()})

    return render(
        request,
        'gerenciar_sessoes.html',
        {'form': form, 'sessions': sessions, 'rooms': rooms},
    )


@staff_required
def remover_sessao(request, session_uid):
    if request.method == 'POST':
        sess = get_object_or_404(Session.objects.select_related('movie', 'room'), uid=session_uid)
        snap = snapshot_session(sess)
        label = str(sess)
        if sess.orders.exists() or sess.seat_reservations.exists():
            sess.is_active = False
            sess.save(update_fields=['is_active'])
            log_admin_action(
                request,
                action='update',
                entity_type='Session',
                entity_id=sess.uid,
                entity_label=label,
                changes={'is_active': {'old': True, 'new': False}},
            )
            messages.info(request, 'Sessão desativada (possui ingressos vinculados).')
        else:
            sess_id = sess.uid
            sess.delete()
            log_admin_action(
                request,
                action='delete',
                entity_type='Session',
                entity_id=sess_id,
                entity_label=label,
                changes=snap,
            )
            messages.success(request, 'Sessão removida com sucesso.')
    return redirect('gerenciar_sessoes')


@staff_required
def auditoria_adm(request):
    logs_qs = AuditLog.objects.select_related('actor').all()

    entity_type = (request.GET.get('entity_type') or '').strip()
    action = (request.GET.get('action') or '').strip()
    q = (request.GET.get('q') or '').strip()

    if entity_type:
        logs_qs = logs_qs.filter(entity_type=entity_type)
    if action:
        logs_qs = logs_qs.filter(action=action)
    if q:
        logs_qs = logs_qs.filter(
            Q(actor_username__icontains=q)
            | Q(entity_label__icontains=q)
            | Q(entity_id__icontains=q)
        )

    paginator = Paginator(logs_qs, 25)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'page_obj': page_obj,
        'action_choices': AuditLog.ACTION_CHOICES,
        'entity_choices': ['Movie', 'MovieCategory', 'Session', 'Comida', 'Order'],
        'filters': {'entity_type': entity_type, 'action': action, 'q': q},
    }
    return render(request, 'auditoria_adm.html', context)


@staff_required
def lista_filmes(request):
    movies = Movie.objects.select_related('category').prefetch_related('sessions').all()
    return render(request, 'lista_filmes.html', {'movies': movies})


@staff_required
def add_movie(request):
    if request.method == 'POST':
        form = MovieForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                movie = form.save()
                sync_movie_legacy_showtimes(movie, prune_missing=False)
                log_admin_action(
                    request,
                    action='create',
                    entity_type='Movie',
                    entity_id=movie.uid,
                    entity_label=movie.movie_name,
                    changes=snapshot_movie(movie),
                )
            messages.success(request, f'Filme "{movie.movie_name}" cadastrado.')
            return redirect('lista_filmes')
    else:
        form = MovieForm()
    return render(request, 'cadastro_filme.html', {'form': form})


@staff_required
def editar_filme(request, movie_uid=None):
    movies = Movie.objects.select_related('category').all()
    selected_movie = None
    if movie_uid:
        selected_movie = get_object_or_404(Movie, uid=movie_uid)

    if request.method == 'POST':
        if not selected_movie:
            messages.error(request, 'Selecione um filme para editar.')
            return redirect('editar_filme')
        before = snapshot_movie(selected_movie)
        form = MovieForm(request.POST, instance=selected_movie)
        if form.is_valid():
            with transaction.atomic():
                movie = form.save()
                # A1: Session é a fonte única de agenda; editar filme nunca apaga/desativa sessões manuais
                after = snapshot_movie(movie)
                log_admin_action(
                    request,
                    action='update',
                    entity_type='Movie',
                    entity_id=movie.uid,
                    entity_label=movie.movie_name,
                    changes=compute_diff(before, after),
                )
            messages.success(request, 'Filme atualizado com sucesso.')
            return redirect('lista_filmes')
        messages.error(request, 'Corrija os campos destacados antes de salvar.')
    else:
        form = MovieForm(instance=selected_movie) if selected_movie else None

    return render(
        request,
        'editar_filme.html',
        {'movies': movies, 'form': form, 'selected_movie': selected_movie},
    )


@staff_required
def remover_filme(request):
    movies = Movie.objects.select_related('category').all()
    if request.method == 'POST':
        filme_uid = request.POST.get('filme_uid') or request.POST.get('movie_uid')
        if filme_uid:
            movie = get_object_or_404(Movie, uid=filme_uid)
            # M3: Protege histórico de pedidos e SeatReservation contra exclusão em cascata
            if (
                Order.objects.filter(movie=movie).exists()
                or SeatReservation.objects.filter(movie=movie).exists()
            ):
                messages.error(
                    request,
                    f'Não é possível excluir "{movie.movie_name}" porque já possui ingressos vendidos. '
                    'Desative suas sessões em Salas e Sessões.',
                )
                return redirect('lista_filmes')
            snap = snapshot_movie(movie)
            name = movie.movie_name
            uid_str = str(movie.uid)
            with transaction.atomic():
                movie.delete()
                log_admin_action(
                    request,
                    action='delete',
                    entity_type='Movie',
                    entity_id=uid_str,
                    entity_label=name,
                    changes=snap,
                )
            messages.success(request, f'Filme "{name}" removido com sucesso.')
            return redirect('lista_filmes')
        messages.error(request, 'Nenhum filme informado para remoção.')
    return render(request, 'remover_filme.html', {'movies': movies})


@staff_required
def delete_movie_by_name(request):
    if request.method == 'POST':
        movie_name = (request.POST.get('movie_name') or '').strip()
        if not movie_name:
            messages.error(request, 'Informe o nome do filme.')
            return redirect('remover_filme')
        qs = list(Movie.objects.select_related('category').filter(movie_name__iexact=movie_name))
        if qs:
            blocked = []
            removed = 0
            for movie in qs:
                if (
                    Order.objects.filter(movie=movie).exists()
                    or SeatReservation.objects.filter(movie=movie).exists()
                ):
                    blocked.append(movie.movie_name)
                    continue
                snap = snapshot_movie(movie)
                uid_str = str(movie.uid)
                label = movie.movie_name
                with transaction.atomic():
                    movie.delete()
                    log_admin_action(
                        request,
                        action='delete',
                        entity_type='Movie',
                        entity_id=uid_str,
                        entity_label=label,
                        changes=snap,
                    )
                removed += 1
            if blocked:
                messages.error(
                    request,
                    f'Não é possível excluir {", ".join(blocked)} porque já possui ingressos vendidos.',
                )
            if removed:
                messages.success(request, 'Filme removido com sucesso!')
        else:
            messages.error(request, f'Filme "{movie_name}" não encontrado.')
        return redirect('remover_filme')

    movies = Movie.objects.select_related('category').all()
    return render(request, 'remover_filme.html', {'movies': movies})


@staff_required
def adicionar_genero(request):
    generos = MovieCategory.objects.annotate(movie_count=Count('movies'))
    if request.method == 'POST':
        form2 = CategoryForm(request.POST)
        if form2.is_valid():
            cat = form2.save()
            log_admin_action(
                request,
                action='create',
                entity_type='MovieCategory',
                entity_id=cat.uid,
                entity_label=cat.category_name,
                changes={'category_name': cat.category_name},
            )
            messages.success(request, f'Gênero "{cat.category_name}" adicionado.')
            return redirect('adicionar_genero')
    else:
        form2 = CategoryForm()
    return render(
        request,
        'adicionar_genero.html',
        {'form2': form2, 'generos': generos},
    )


@staff_required
def remover_genero(request):
    if request.method == 'POST':
        genero_uid = request.POST.get('genero_uid')
        if genero_uid:
            genero = get_object_or_404(MovieCategory, uid=genero_uid)
            name = genero.category_name
            uid_str = str(genero.uid)
            genero.delete()
            log_admin_action(
                request,
                action='delete',
                entity_type='MovieCategory',
                entity_id=uid_str,
                entity_label=name,
                changes={'category_name': name},
            )
            messages.success(request, f'Gênero "{name}" removido.')
            return redirect('remover_genero')
    generos = MovieCategory.objects.annotate(movie_count=Count('movies'))
    return render(request, 'remover_genero.html', {'generos': generos})


@staff_required
def adicionar_comida(request):
    comidas = Comida.objects.all()
    if request.method == 'POST':
        form = ComidaForm(request.POST, request.FILES)
        if form.is_valid():
            comida = form.save()
            log_admin_action(
                request,
                action='create',
                entity_type='Comida',
                entity_id=comida.id,
                entity_label=comida.nome,
                changes={'nome': comida.nome, 'preco': str(comida.preco)},
            )
            messages.success(request, f'"{comida.nome}" adicionado à bomboniere.')
            return redirect('adicionar_comida')
    else:
        form = ComidaForm()
    return render(
        request, 'adicionar_comida.html', {'form': form, 'comidas': comidas}
    )


@staff_required
def remover_comida(request):
    if request.method == 'POST':
        comida_id = request.POST.get('comida')
        if comida_id:
            comida = get_object_or_404(Comida, id=comida_id)
            name = comida.nome
            cid = comida.id
            price_str = str(comida.preco)
            comida.delete()
            log_admin_action(
                request,
                action='delete',
                entity_type='Comida',
                entity_id=cid,
                entity_label=name,
                changes={'nome': name, 'preco': price_str},
            )
            messages.success(request, f'"{name}" removido da bomboniere.')
            return redirect('remover_comida')
    comidas = Comida.objects.all()
    return render(request, 'remover_comida.html', {'comidas': comidas})
