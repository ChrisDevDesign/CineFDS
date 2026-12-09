from decimal import Decimal
from functools import wraps
import re
import secrets

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import CategoryForm, ComidaForm, MovieForm, ProfileForm
from .models import (
    Cart,
    CartFoodItem,
    CartItems,
    Comida,
    Movie,
    MovieCategory,
    Order,
    Rating,
    SeatReservation,
)

SEAT_ROWS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
SEAT_COLS = list(range(1, 13))
VALID_SEAT_CODES = {f'{row}{col}' for row in SEAT_ROWS for col in SEAT_COLS}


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


def _generate_order_code():
    while True:
        code = f'FDS-{secrets.token_hex(3).upper()}'
        if not Order.objects.filter(code=code).exists():
            return code


def home(request):
    category_uid = request.GET.get('categoria', '').strip()
    categories = MovieCategory.objects.annotate(movie_count=Count('movies'))
    movies_qs = Movie.objects.select_related('category').all()
    active_category = None

    if category_uid:
        active_category = MovieCategory.objects.filter(uid=category_uid).first()
        if active_category:
            movies_qs = movies_qs.filter(category=active_category)

    all_movies = list(Movie.objects.select_related('category').all())
    featured_movie = all_movies[0] if all_movies else None
    movies = list(movies_qs)
    comidas = Comida.objects.all()[:6]

    context = {
        'movies': movies,
        'featured_movie': featured_movie,
        'categories': categories,
        'active_category': active_category,
        'comidas': comidas,
        'range': range(1, 6),
    }
    return render(request, 'home.html', context)


def movie_detail(request, movie_uid):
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

    context = {
        'movie': movie,
        'formatted_duration': movie.get_duration_display,
        'user_rating': user_rating,
        'community_avg': round(stats['avg'], 1) if stats['avg'] else None,
        'community_count': stats['total'] or 0,
        'related_movies': related_movies,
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
    if query:
        movies = Movie.objects.select_related('category').filter(
            movie_name__icontains=query
        )
    else:
        movies = Movie.objects.select_related('category').all()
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

        if not username or not password:
            messages.error(request, 'Informe usuário e senha para entrar.')
            return render(request, 'login.html', {'next': next_url})

        user_obj = authenticate(request, username=username, password=password)
        if user_obj is not None:
            login(request, user_obj)
            messages.success(request, f'Bem-vindo de volta, {user_obj.username}.')
            return redirect(_safe_next_url(request))

        messages.error(request, 'Usuário ou senha incorretos.')
        return render(
            request,
            'login.html',
            {'next': request.POST.get('next', ''), 'username_value': username},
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

        if not username or not password:
            messages.error(request, 'Preencha nome de usuário e senha.')
            return render(
                request,
                'register.html',
                {'next': next_url, 'username_value': username, 'email_value': email},
            )

        if password_confirm is not None and password != password_confirm:
            messages.error(request, 'As senhas informadas não coincidem.')
            return render(
                request,
                'register.html',
                {'next': next_url, 'username_value': username, 'email_value': email},
            )

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, 'Este nome de usuário já está em uso.')
            return render(
                request,
                'register.html',
                {'next': next_url, 'username_value': username, 'email_value': email},
            )

        try:
            validate_password(password)
        except ValidationError as exc:
            for err in exc.messages:
                messages.error(request, err)
            return render(
                request,
                'register.html',
                {'next': next_url, 'username_value': username, 'email_value': email},
            )

        user_obj = User.objects.create_user(
            username=username, email=email, password=password
        )
        login(request, user_obj)
        messages.success(request, 'Conta criada com sucesso.')
        return redirect(_safe_next_url(request))

    return render(request, 'register.html', {'next': next_url})


def logout_view(request):
    logout(request)
    messages.info(request, 'Você saiu da sua conta.')
    return redirect('home')


@login_required(login_url='/login/')
def add_cart(request, movie_uid):
    movie_obj = get_object_or_404(Movie, uid=movie_uid)
    cart_obj = _get_open_cart(request.user, create=True)

    default_showtime = movie_obj.showtimes[0] if movie_obj.showtimes else 'Sessão única'
    requested_showtime = (
        request.POST.get('showtime')
        or request.GET.get('showtime')
        or default_showtime
    ).strip()
    if movie_obj.showtimes and requested_showtime not in movie_obj.showtimes:
        requested_showtime = default_showtime

    # Mantém a reserva de sala consistente: 1 filme/sessão por carrinho aberto.
    existing_items = list(cart_obj.cart_items.select_related('movie').all())
    if existing_items and (
        existing_items[0].movie_id != movie_obj.uid
        or existing_items[0].showtime != requested_showtime
    ):
        cart_obj.cart_items.all().delete()
        cart_obj.food_items.all().delete()
        request.session.pop('checkout_seats', None)
        messages.info(
            request,
            f'Carrinho atualizado para "{movie_obj.movie_name}" ({requested_showtime}).',
        )

    if request.method == 'POST' and (
        'inteira_qty' in request.POST or 'meia_qty' in request.POST
    ):
        try:
            inteira_qty = max(0, min(10, int(request.POST.get('inteira_qty', 0))))
            meia_qty = max(0, min(10, int(request.POST.get('meia_qty', 0))))
        except (TypeError, ValueError):
            inteira_qty, meia_qty = 1, 0

        if inteira_qty + meia_qty == 0:
            messages.error(request, 'Selecione pelo menos um ingresso.')
            return redirect('movie_detail', movie_uid=movie_obj.uid)

        for ticket_type, qty in [
            (CartItems.TICKET_INTEIRA, inteira_qty),
            (CartItems.TICKET_MEIA, meia_qty),
        ]:
            if qty > 0:
                item, created = CartItems.objects.get_or_create(
                    cart=cart_obj,
                    movie=movie_obj,
                    ticket_type=ticket_type,
                    showtime=requested_showtime,
                    defaults={'quantity': qty},
                )
                if not created:
                    item.quantity = min(10, item.quantity + qty)
                    item.save(update_fields=['quantity'])

        request.session.pop('checkout_seats', None)
        messages.success(
            request,
            f'Ingressos de "{movie_obj.movie_name}" adicionados ao carrinho.',
        )
        return redirect('cart')

    ticket_type = request.POST.get('ticket_type') or request.GET.get(
        'ticket_type', CartItems.TICKET_INTEIRA
    )
    if ticket_type not in (CartItems.TICKET_INTEIRA, CartItems.TICKET_MEIA):
        ticket_type = CartItems.TICKET_INTEIRA

    item, created = CartItems.objects.get_or_create(
        cart=cart_obj,
        movie=movie_obj,
        ticket_type=ticket_type,
        showtime=requested_showtime,
        defaults={'quantity': 1},
    )
    if not created:
        item.quantity = min(10, item.quantity + 1)
        item.save(update_fields=['quantity'])

    request.session.pop('checkout_seats', None)
    messages.success(
        request,
        f'"{movie_obj.movie_name}" ({requested_showtime}) adicionado ao carrinho.',
    )
    return redirect('cart')


@login_required(login_url='/login/')
def cart(request):
    cart_obj = _get_open_cart(request.user, create=False)
    items = (
        list(cart_obj.cart_items.select_related('movie', 'movie__category').all())
        if cart_obj
        else []
    )
    food_items = (
        list(cart_obj.food_items.select_related('comida').all()) if cart_obj else []
    )
    primary_movie = items[0].movie if items else None
    current_showtime = items[0].showtime if items else ''

    context = {
        'carts': cart_obj,
        'items': items,
        'food_items': food_items,
        'primary_movie': primary_movie,
        'current_showtime': current_showtime,
        'total_tickets': cart_obj.total_tickets if cart_obj else 0,
        'tickets_subtotal': cart_obj.tickets_subtotal if cart_obj else Decimal('0.00'),
        'foods_subtotal': cart_obj.foods_subtotal if cart_obj else Decimal('0.00'),
        'total_price': cart_obj.total_price if cart_obj else Decimal('0.00'),
    }
    return render(request, 'cart.html', context)


@login_required(login_url='/login/')
def update_cart_item(request, cart_item_uid):
    if request.method != 'POST':
        return redirect('cart')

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
            cart_item.delete()
            request.session.pop('checkout_seats', None)
            messages.info(request, 'Item removido do carrinho.')
            return redirect('cart')
        cart_item.quantity -= 1
    elif action == 'set_type':
        new_type = request.POST.get('ticket_type', '')
        if new_type in (CartItems.TICKET_INTEIRA, CartItems.TICKET_MEIA):
            existing = (
                CartItems.objects.filter(
                    cart=cart_item.cart,
                    movie=cart_item.movie,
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
                request.session.pop('checkout_seats', None)
                return redirect('cart')
            cart_item.ticket_type = new_type
    elif action == 'set_showtime':
        new_showtime = (request.POST.get('showtime') or '').strip()
        if new_showtime and (
            not cart_item.movie.showtimes or new_showtime in cart_item.movie.showtimes
        ):
            cart_item.cart.cart_items.filter(movie=cart_item.movie).update(
                showtime=new_showtime
            )
            request.session.pop('checkout_seats', None)
            messages.success(request, f'Horário atualizado para {new_showtime}.')
            return redirect('cart')

    cart_item.save()
    request.session.pop('checkout_seats', None)
    return redirect('cart')


@login_required(login_url='/login/')
def remove_cart_item(request, cart_item_uid):
    cart_item = get_object_or_404(
        CartItems,
        uid=cart_item_uid,
        cart__user=request.user,
        cart__is_paid=False,
    )
    cart_item.delete()
    request.session.pop('checkout_seats', None)
    messages.info(request, 'Item removido do carrinho.')
    return redirect('cart')


@login_required(login_url='/login/')
def escolha_acento(request):
    cart_obj = _get_open_cart(request.user, create=False)
    if not cart_obj or not cart_obj.cart_items.exists():
        messages.error(request, 'Adicione pelo menos um ingresso ao carrinho antes de escolher os assentos.')
        return redirect('cart')

    items = list(cart_obj.cart_items.select_related('movie').all())
    primary_movie = items[0].movie
    showtime = items[0].showtime or (
        primary_movie.showtimes[0] if primary_movie.showtimes else 'Sessão única'
    )
    total_tickets = cart_obj.total_tickets

    occupied_seats = set(
        SeatReservation.objects.filter(
            movie=primary_movie, showtime=showtime
        ).values_list('seat_code', flat=True)
    )

    comidas = list(Comida.objects.all())
    existing_food_map = {
        fi.comida_id: fi.quantity for fi in cart_obj.food_items.all()
    }

    if request.method == 'POST':
        raw_seats = request.POST.get('selected_seats', '')
        chosen_seats = [
            s.strip().upper() for s in raw_seats.split(',') if s.strip()
        ]
        # Preserva ordem sem duplicatas
        chosen_seats = list(dict.fromkeys(chosen_seats))

        invalid = [s for s in chosen_seats if s not in VALID_SEAT_CODES]
        if invalid:
            messages.error(request, 'Um ou mais assentos selecionados são inválidos.')
        elif len(chosen_seats) != total_tickets:
            messages.error(
                request,
                f'Selecione exatamente {total_tickets} '
                f'{"assento" if total_tickets == 1 else "assentos"} para continuar.',
            )
        elif any(s in occupied_seats for s in chosen_seats):
            messages.error(
                request,
                'Um dos assentos escolhidos já foi reservado. Escolha outra poltrona.',
            )
        else:
            # Atualiza bomboniere no carrinho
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
            return redirect('payment')

    selected_seats = [
        s
        for s in request.session.get('checkout_seats', [])
        if s in VALID_SEAT_CODES and s not in occupied_seats
    ][:total_tickets]

    seat_grid = []
    for row in SEAT_ROWS:
        row_seats = []
        for col in SEAT_COLS:
            code = f'{row}{col}'
            row_seats.append(
                {
                    'code': code,
                    'col': col,
                    'occupied': code in occupied_seats,
                    'selected': code in selected_seats,
                }
            )
        seat_grid.append({'label': row, 'seats': row_seats})

    comidas_with_qty = [
        {'comida': c, 'qty': existing_food_map.get(c.id, 0)} for c in comidas
    ]

    context = {
        'movie': primary_movie,
        'showtime': showtime,
        'items': items,
        'total_tickets': total_tickets,
        'tickets_subtotal': cart_obj.tickets_subtotal,
        'seat_grid': seat_grid,
        'selected_seats': selected_seats,
        'comidas_with_qty': comidas_with_qty,
        'comidas': comidas,
    }
    return render(request, 'escolha_acento.html', context)


@login_required(login_url='/login/')
def payment(request):
    cart_obj = _get_open_cart(request.user, create=False)
    if not cart_obj or not cart_obj.cart_items.exists():
        messages.error(request, 'Seu carrinho está vazio.')
        return redirect('cart')

    items = list(cart_obj.cart_items.select_related('movie').all())
    food_items = list(cart_obj.food_items.select_related('comida').all())
    primary_movie = items[0].movie
    showtime = items[0].showtime or (
        primary_movie.showtimes[0] if primary_movie.showtimes else 'Sessão única'
    )
    total_tickets = cart_obj.total_tickets
    selected_seats = request.session.get('checkout_seats', [])

    if len(selected_seats) != total_tickets:
        messages.error(request, 'Escolha seus assentos antes de prosseguir para o pagamento.')
        return redirect('escolha_acento')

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
            'numero_cartao': numero_cartao,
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
            try:
                with transaction.atomic():
                    conflict = SeatReservation.objects.filter(
                        movie=primary_movie,
                        showtime=showtime,
                        seat_code__in=selected_seats,
                    ).exists()
                    if conflict:
                        messages.error(
                            request,
                            'Um dos assentos foi reservado enquanto você finalizava. Escolha novas poltronas.',
                        )
                        return redirect('escolha_acento')

                    tickets_summary = ', '.join(
                        f'{it.quantity}× {it.get_ticket_type_display()}'
                        for it in items
                    )
                    foods_summary = ', '.join(
                        f'{fi.quantity}× {fi.comida.nome}' for fi in food_items
                    )

                    order = Order.objects.create(
                        code=_generate_order_code(),
                        user=request.user,
                        movie=primary_movie,
                        movie_name_snapshot=primary_movie.movie_name,
                        showtime=showtime,
                        seats_summary=', '.join(selected_seats),
                        tickets_summary=tickets_summary,
                        foods_summary=foods_summary,
                        payment_method=payment_method,
                        payer_name=nome,
                        payer_document=cpf_digits[-4:] if cpf_digits else '',
                        total_amount=cart_obj.total_price,
                    )

                    for seat_code in selected_seats:
                        SeatReservation.objects.create(
                            order=order,
                            movie=primary_movie,
                            showtime=showtime,
                            seat_code=seat_code,
                        )

                    cart_obj.is_paid = True
                    cart_obj.save(update_fields=['is_paid'])
                    request.session.pop('checkout_seats', None)
                    request.session['last_order_code'] = order.code

                messages.success(request, 'Pagamento confirmado. Seu ingresso está pronto.')
                return redirect('order_ticket', order_code=order.code)
            except IntegrityError:
                messages.error(
                    request,
                    'Não foi possível reservar os assentos selecionados. Tente novamente.',
                )
                return redirect('escolha_acento')

    context = {
        'movie': primary_movie,
        'showtime': showtime,
        'items': items,
        'food_items': food_items,
        'selected_seats': selected_seats,
        'tickets_subtotal': cart_obj.tickets_subtotal,
        'foods_subtotal': cart_obj.foods_subtotal,
        'total_price': cart_obj.total_price,
        'form_data': form_data,
    }
    return render(request, 'payment.html', context)


@login_required(login_url='/login/')
def order_ticket(request, order_code):
    order = get_object_or_404(
        Order.objects.select_related('movie', 'movie__category'),
        code=order_code,
        user=request.user,
    )
    return render(request, 'pag_fim.html', {'order': order})


@login_required(login_url='/login/')
def pag_fim(request):
    last_code = request.session.get('last_order_code')
    order = None
    if last_code:
        order = Order.objects.filter(code=last_code, user=request.user).first()
    if not order:
        order = Order.objects.filter(user=request.user).first()
    if not order:
        messages.info(request, 'Você ainda não possui ingressos emitidos.')
        return redirect('home')
    return render(request, 'pag_fim.html', {'order': order})


@login_required(login_url='/login/')
def payment_success(request):
    return redirect('pag_fim')


@login_required(login_url='/login/')
def usuario(request):
    orders = Order.objects.filter(user=request.user).select_related('movie')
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
# Painel Administrativo (restrito a staff)
# ==============================================================================


@staff_required
def pagina_adm(request):
    context = {
        'movies_count': Movie.objects.count(),
        'categories_count': MovieCategory.objects.count(),
        'comidas_count': Comida.objects.count(),
        'orders_count': Order.objects.count(),
        'recent_movies': Movie.objects.select_related('category').all()[:6],
        'recent_orders': Order.objects.select_related('user').all()[:6],
    }
    return render(request, 'pagina_adm.html', context)


@staff_required
def lista_filmes(request):
    movies = Movie.objects.select_related('category').all()
    return render(request, 'lista_filmes.html', {'movies': movies})


@staff_required
def add_movie(request):
    if request.method == 'POST':
        form = MovieForm(request.POST)
        if form.is_valid():
            movie = form.save()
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
        form = MovieForm(request.POST, instance=selected_movie)
        if form.is_valid():
            form.save()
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
            name = movie.movie_name
            movie.delete()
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
        qs = Movie.objects.filter(movie_name__iexact=movie_name)
        deleted_count, _ = qs.delete()
        if deleted_count > 0:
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
            genero.delete()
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
            comida.delete()
            messages.success(request, f'"{name}" removido da bomboniere.')
            return redirect('remover_comida')
    comidas = Comida.objects.all()
    return render(request, 'remover_comida.html', {'comidas': comidas})
