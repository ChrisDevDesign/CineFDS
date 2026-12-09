from datetime import date, time, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
import threading
import uuid

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.core.signing import BadSignature
from django.test import RequestFactory, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .admin import AuditLogAdmin
from .audit import compute_diff
from .models import (
    AuditLog,
    Cart,
    CartFoodItem,
    CartItems,
    Comida,
    Movie,
    MovieCategory,
    Order,
    Room,
    SeatHold,
    SeatReservation,
    Session,
)
from .ratelimit import get_client_ip
from .services.reservations import (
    SeatConflictError,
    SessionInactiveError,
    acquire_seat_holds,
    cleanup_expired_holds,
    get_session_seat_map,
    release_seat_holds,
)
from .services.scheduling import (
    get_available_room,
    get_default_room,
    resolve_session,
    sync_movie_legacy_showtimes,
)
from .tickets import (
    build_ticket_token,
    build_ticket_validation_url,
    extract_ticket_token,
    render_ticket_qr_svg,
    verify_ticket_token,
)


class CineFDSAuditTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.staff_user = User.objects.create_superuser(
            username='admin_test',
            email='admin@cinefds.local',
            password='StrongPassword123',
        )
        self.user = User.objects.create_user(
            username='cliente_a',
            email='a@cinefds.local',
            password='StrongPassword123',
        )
        self.other_user = User.objects.create_user(
            username='cliente_b',
            email='b@cinefds.local',
            password='StrongPassword123',
        )
        self.category = MovieCategory.objects.create(category_name='Drama')
        self.movie = Movie.objects.create(
            category=self.category,
            movie_name='Ainda Estou Aqui',
            price=32,
            images='https://example.com/poster.jpg',
            rating=5,
            sinopse='Sinopse de teste.',
            duration_minutes=137,
            horario1=time(18, 0),
            horario2=time(20, 30),
        )
        self.comida = Comida.objects.create(
            nome='Pipoca Grande',
            preco=Decimal('19.90'),
        )

    def test_public_pages_render(self):
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Ainda Estou Aqui')
        self.assertNotContains(resp, 'None')

        detail_resp = self.client.get(reverse('movie_detail', args=[self.movie.uid]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, '2h 17min')

        search_resp = self.client.get(reverse('search_movies'), {'q': 'Ainda'})
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, '2h 17min')
        self.assertNotContains(search_resp, '--:--')

    def test_admin_routes_require_staff(self):
        admin_urls = [
            reverse('pagina_adm'),
            reverse('gerenciar_sessoes'),
            reverse('auditoria_adm'),
            reverse('validar_ingresso'),
            reverse('lista_filmes'),
            reverse('cadastro_filme'),
            reverse('editar_filme'),
            reverse('remover_filme'),
            reverse('adicionar_genero'),
            reverse('remover_genero'),
            reverse('adicionar_comida'),
            reverse('remover_comida'),
        ]

        # Anônimo -> redireciona para login
        for url in admin_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f'Anônimo acessou {url}')
            self.assertIn('/login/', resp.url)

        # Usuário comum -> redireciona para home com bloqueio
        self.client.force_login(self.user)
        for url in admin_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f'Cliente comum acessou {url}')
            self.assertEqual(resp.url, reverse('home'))

        # Staff -> acesso liberado
        self.client.force_login(self.staff_user)
        for url in admin_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Staff falhou em {url}')

    def test_remove_movie_by_uid_and_by_name(self):
        self.client.force_login(self.staff_user)

        resp = self.client.post(
            reverse('remover_filme'),
            {'filme_uid': str(self.movie.uid)},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Movie.objects.filter(uid=self.movie.uid).exists())

        resp_missing = self.client.post(
            reverse('delete_movie_by_name'),
            {'movie_name': 'Filme Inexistente'},
            follow=True,
        )
        self.assertContains(resp_missing, 'não encontrado')

        movie2 = Movie.objects.create(
            category=self.category,
            movie_name='Filme Alvo',
            price=25,
            images='https://example.com/2.jpg',
        )
        resp_ok = self.client.post(
            reverse('delete_movie_by_name'),
            {'movie_name': 'filme alvo'},
            follow=True,
        )
        self.assertFalse(Movie.objects.filter(uid=movie2.uid).exists())
        self.assertContains(resp_ok, 'Filme removido com sucesso!')

    def test_cart_empty_state_and_idor_protection(self):
        self.client.force_login(self.user)

        resp_empty = self.client.get(reverse('cart'))
        self.assertEqual(resp_empty.status_code, 200)
        self.assertContains(resp_empty, 'Seu carrinho está vazio')

        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '18:00', 'inteira_qty': 1, 'meia_qty': 0},
        )
        item = CartItems.objects.get(cart__user=self.user)

        self.client.force_login(self.other_user)
        resp_idor = self.client.get(reverse('remove_cart', args=[item.uid]))
        self.assertEqual(resp_idor.status_code, 404)
        self.assertTrue(CartItems.objects.filter(uid=item.uid).exists())

    def test_full_checkout_meia_seats_foods_and_double_booking_block(self):
        self.client.force_login(self.user)

        resp = self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '20:30', 'inteira_qty': 1, 'meia_qty': 1},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        cart = Cart.objects.get(user=self.user, is_paid=False)
        self.assertEqual(cart.total_tickets, 2)
        self.assertEqual(cart.tickets_subtotal, Decimal('48.00'))

        resp_bad_seats = self.client.post(
            reverse('escolha_acento'),
            {'selected_seats': 'E6'},
            follow=True,
        )
        self.assertContains(resp_bad_seats, 'Selecione exatamente 2 assentos')

        resp_seats = self.client.post(
            reverse('escolha_acento'),
            {
                'selected_seats': 'E6,E7',
                f'comida_{self.comida.id}': '1',
            },
        )
        self.assertRedirects(resp_seats, reverse('payment'))

        cart.refresh_from_db()
        self.assertEqual(cart.foods_subtotal, Decimal('19.90'))
        self.assertEqual(cart.total_price, Decimal('67.90'))

        resp_bad_pay = self.client.post(
            reverse('payment'),
            {
                'payment_method': 'cartao',
                'nome': 'Cliente A',
                'cpf': '123',
                'numero_cartao': '123',
                'endereco': '',
            },
            follow=True,
        )
        self.assertContains(resp_bad_pay, 'CPF com 11 dígitos')
        self.assertEqual(Order.objects.count(), 0)

        resp_pay = self.client.post(
            reverse('payment'),
            {
                'payment_method': 'pix',
                'nome': 'Cliente A',
            },
            follow=True,
        )
        self.assertEqual(resp_pay.status_code, 200)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(order.total_amount, Decimal('67.90'))
        self.assertEqual(order.seats_summary, 'E6, E7')
        self.assertIn('Pipoca Grande', order.foods_summary)
        self.assertContains(resp_pay, order.code)
        self.assertContains(resp_pay, 'E6, E7')

        cart.refresh_from_db()
        self.assertTrue(cart.is_paid)

        self.client.force_login(self.other_user)
        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '20:30', 'inteira_qty': 1, 'meia_qty': 0},
        )
        resp_conflict = self.client.post(
            reverse('escolha_acento'),
            {'selected_seats': 'E6'},
            follow=True,
        )
        self.assertContains(resp_conflict, 'já foi reservado')
        self.assertEqual(
            SeatReservation.objects.filter(
                movie=self.movie, showtime='20:30', seat_code='E6'
            ).count(),
            1,
        )

    def test_profile_requires_login_and_keeps_session_on_password_change(self):
        resp_anon = self.client.get(reverse('usuario'))
        self.assertEqual(resp_anon.status_code, 302)
        self.assertIn('/login/', resp_anon.url)

        self.client.force_login(self.user)

        resp_dup = self.client.post(
            reverse('usuario'),
            {'username': 'cliente_b', 'email': 'a@cinefds.local', 'password': ''},
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertContains(resp_dup, 'já está em uso')

        resp_pwd = self.client.post(
            reverse('usuario'),
            {
                'username': 'cliente_a',
                'email': 'novo@cinefds.local',
                'password': 'NovaSenhaSegura99',
            },
            follow=True,
        )
        self.assertEqual(resp_pwd.status_code, 200)
        self.assertTrue(resp_pwd.wsgi_request.user.is_authenticated)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NovaSenhaSegura99'))

    def test_movie_rating(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('rate_movie', args=[self.movie.uid]),
            {'score': '4'},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Sua avaliação (4/5) foi registrada.')
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.rating, 4)

    def test_accessibility_and_ux_guidelines(self):
        home_resp = self.client.get(reverse('home'))
        self.assertContains(home_resp, 'href="#main-content"')
        self.assertContains(home_resp, 'id="main-content"')
        self.assertContains(home_resp, 'name="theme-color"')
        self.assertContains(home_resp, 'aria-current="page"')
        self.assertContains(home_resp, '<h1 ')

        filtered_resp = self.client.get(
            reverse('home'), {'categoria': str(self.category.uid)}
        )
        self.assertEqual(filtered_resp.status_code, 200)
        self.assertContains(filtered_resp, '<h1 class="section-title">')

        self.client.force_login(self.user)
        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '18:00', 'inteira_qty': 1, 'meia_qty': 0},
        )
        seat_resp = self.client.get(reverse('escolha_acento'))
        self.assertEqual(seat_resp.status_code, 200)
        self.assertContains(seat_resp, 'aria-live="polite"')
        self.assertContains(seat_resp, 'aria-current="step"')
        # 4o estado "Em reserva" na legenda
        self.assertContains(seat_resp, 'Em reserva')
        self.assertContains(seat_resp, 'seat-swatch is-locked')

        self.client.logout()
        bad_login = self.client.post(
            reverse('login'), {'username': 'nao_existe', 'password': 'err'}
        )
        self.assertContains(bad_login, 'role="alert"')

        css_path = Path(__file__).resolve().parent / 'static' / 'css' / 'cinema.css'
        css_text = css_path.read_text(encoding='utf-8')
        self.assertNotIn('transition: all', css_text)
        self.assertIn('scroll-margin-top:', css_text)
        self.assertIn('touch-action: manipulation', css_text)
        self.assertIn('forced-colors: active', css_text)


class Phase2SchedulingAndSessionsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.staff = User.objects.create_superuser('staff_s', 's@c.local', 'StrongPass123')
        self.user = User.objects.create_user('user_s', 'u@c.local', 'StrongPass123')
        self.category = MovieCategory.objects.create(category_name='Sci-Fi')
        self.movie = Movie.objects.create(
            category=self.category,
            movie_name='Interestelar',
            price=36,
            images='https://example.com/int.jpg',
            rating=5,
            sinopse='Viagem espacial.',
            duration_minutes=169,
            horario1=time(16, 0),
        )
        self.room1 = Room.objects.create(name='Sala A', slug='sala-a-sched', room_type='padrao')
        self.room2 = Room.objects.create(
            name='Sala B · IMAX', slug='sala-b-sched', room_type='imax', rows=10, cols=14, aisle_after_col=7
        )

    def test_same_seat_allowed_across_different_rooms_and_dates(self):
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)
        sess_today_r1 = Session.objects.create(
            movie=self.movie, room=self.room1, session_date=today, start_time=time(19, 0)
        )
        sess_today_r2 = Session.objects.create(
            movie=self.movie, room=self.room2, session_date=today, start_time=time(19, 0)
        )
        sess_tomorrow_r1 = Session.objects.create(
            movie=self.movie, room=self.room1, session_date=tomorrow, start_time=time(19, 0)
        )

        # Mesmo assento A1 em sessões distintas é válido
        order = Order.objects.create(
            user=self.user,
            movie=self.movie,
            session=sess_today_r1,
            movie_name_snapshot=self.movie.movie_name,
            showtime='19:00',
            total_amount=Decimal('36.00'),
        )
        SeatReservation.objects.create(
            session=sess_today_r1, movie=self.movie, showtime='19:00', seat_code='A1', order=order
        )
        SeatReservation.objects.create(
            session=sess_today_r2, movie=self.movie, showtime='19:00', seat_code='A1', order=order
        )
        SeatReservation.objects.create(
            session=sess_tomorrow_r1, movie=self.movie, showtime='19:00', seat_code='A1', order=order
        )
        self.assertEqual(SeatReservation.objects.filter(seat_code='A1').count(), 3)
        self.assertEqual(self.room2.capacity, 140)
        self.assertIn('J14', self.room2.valid_seat_codes)

    def test_admin_manage_sessions_create_delete_and_soft_deactivate(self):
        self.client.force_login(self.staff)
        today = timezone.localdate()

        resp = self.client.post(
            reverse('gerenciar_sessoes'),
            {
                'movie': str(self.movie.uid),
                'room': str(self.room1.uid),
                'session_date': today.isoformat(),
                'start_time': '21:15',
                'price_override': '42.00',
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        sess = Session.objects.get(movie=self.movie, room=self.room1, start_time=time(21, 15))
        self.assertEqual(sess.effective_price, Decimal('42.00'))
        self.assertEqual(sess.half_price, Decimal('21.00'))
        self.assertTrue(
            AuditLog.objects.filter(entity_type='Session', action='create', entity_id=str(sess.uid)).exists()
        )

        # Sessão sem pedidos -> exclusão definitiva
        resp_del = self.client.post(reverse('remover_sessao', args=[sess.uid]), follow=True)
        self.assertEqual(resp_del.status_code, 200)
        self.assertFalse(Session.objects.filter(uid=sess.uid).exists())
        self.assertTrue(
            AuditLog.objects.filter(entity_type='Session', action='delete', entity_id=str(sess.uid)).exists()
        )

        # Sessão COM pedido vinculado -> soft-deactivate (is_active=False)
        sess2 = Session.objects.create(
            movie=self.movie, room=self.room2, session_date=today, start_time=time(22, 0)
        )
        Order.objects.create(
            user=self.user,
            movie=self.movie,
            session=sess2,
            movie_name_snapshot=self.movie.movie_name,
            showtime='22:00',
            total_amount=Decimal('36.00'),
        )
        resp_soft = self.client.post(reverse('remover_sessao', args=[sess2.uid]), follow=True)
        self.assertContains(resp_soft, 'desativada')
        sess2.refresh_from_db()
        self.assertFalse(sess2.is_active)

    def test_home_and_detail_date_filters_and_seed_and_cleanup_commands(self):
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)
        s1 = Session.objects.create(movie=self.movie, room=self.room1, session_date=today, start_time=time(17, 0))
        Session.objects.create(movie=self.movie, room=self.room2, session_date=tomorrow, start_time=time(20, 0))

        resp_home_date = self.client.get(reverse('home'), {'data': tomorrow.isoformat()})
        self.assertEqual(resp_home_date.status_code, 200)
        self.assertContains(resp_home_date, 'Interestelar')

        resp_detail_date = self.client.get(
            reverse('movie_detail', args=[self.movie.uid]), {'data': tomorrow.isoformat()}
        )
        self.assertEqual(resp_detail_date.status_code, 200)
        self.assertContains(resp_detail_date, 'Sala B')

        # Cria hold expirado e executa comando cleanup_expired_holds
        SeatHold.objects.create(
            session=s1,
            seat_code='B2',
            user=self.user,
            expires_at=timezone.now() - timedelta(minutes=5),
        )
        call_command('cleanup_expired_holds')
        self.assertEqual(SeatHold.objects.count(), 0)

        # seed_cinefds deve rodar de forma idempotente
        call_command('seed_cinefds')
        self.assertGreaterEqual(Room.objects.count(), 4)
        self.assertGreaterEqual(Session.objects.count(), 1)


class Phase2SeatHoldAndIdempotencyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user_a = User.objects.create_user('buyer_a', 'a@c.local', 'StrongPass123')
        self.user_b = User.objects.create_user('buyer_b', 'b@c.local', 'StrongPass123')
        self.cat = MovieCategory.objects.create(category_name='Ação')
        self.movie = Movie.objects.create(
            category=self.cat,
            movie_name='Duna: Parte 2',
            price=40,
            images='https://example.com/duna.jpg',
            rating=5,
            sinopse='Areia.',
            horario1=time(19, 0),
            horario2=time(21, 30),
        )
        self.room = Room.objects.create(name='Sala 1', slug='sala-1-hold')
        self.session = Session.objects.create(
            movie=self.movie,
            room=self.room,
            session_date=timezone.localdate(),
            start_time=time(19, 0),
        )

    def test_seat_hold_lifecycle_conflict_and_expiration(self):
        hold_res = acquire_seat_holds(self.session.uid, ['C4', 'C5'], user=self.user_a)
        self.assertEqual(hold_res['seats'], ['C4', 'C5'])

        # user_b vê C4 como held_by_other e recebe SeatConflictError ao tentar reservar
        seat_map_b = get_session_seat_map(self.session, user=self.user_b)
        self.assertIn('C4', seat_map_b['held_by_other_codes'])
        with self.assertRaises(SeatConflictError):
            acquire_seat_holds(self.session.uid, ['C4'], user=self.user_b)

        # user_a pode renovar o próprio hold
        renewed = acquire_seat_holds(self.session.uid, ['C4', 'C5'], user=self.user_a)
        self.assertEqual(renewed['seats'], ['C4', 'C5'])

        # Expiração libera o assento automaticamente para user_b
        SeatHold.objects.filter(session=self.session).update(
            expires_at=timezone.now() - timedelta(seconds=10)
        )
        holds_b = acquire_seat_holds(self.session.uid, ['C4'], user=self.user_b)
        self.assertEqual(holds_b['seats'], ['C4'])
        self.assertTrue(SeatHold.objects.filter(session=self.session, seat_code='C4', user=self.user_b).exists())

        # Release limpa o hold
        released, remaining = release_seat_holds(self.session.uid, user=self.user_b)
        self.assertEqual(released, ['C4'])
        self.assertEqual(remaining, [])

        # Sessão inativa levanta SessionInactiveError
        self.session.is_active = False
        self.session.save(update_fields=['is_active'])
        with self.assertRaises(SessionInactiveError):
            acquire_seat_holds(self.session.uid, ['D1'], user=self.user_a)

    def test_checkout_idempotency_and_anti_idor_key(self):
        self.client.force_login(self.user_a)
        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'session_uid': str(self.session.uid), 'inteira_qty': 1, 'meia_qty': 0},
        )
        self.client.post(reverse('escolha_acento'), {'selected_seats': 'D5'})

        idem_key = str(uuid.uuid4())
        resp1 = self.client.post(
            reverse('payment'),
            {'payment_method': 'pix', 'nome': 'Comprador A', 'idempotency_key': idem_key},
        )
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertRedirects(resp1, reverse('order_ticket', args=[order.code]))

        # Reenvio (F5 / duplo clique) com a mesma chave mesmo com carrinho já pago redireciona ao mesmo ingresso
        resp2 = self.client.post(
            reverse('payment'),
            {'payment_method': 'pix', 'nome': 'Comprador A', 'idempotency_key': idem_key},
        )
        self.assertEqual(Order.objects.count(), 1)
        self.assertRedirects(resp2, reverse('order_ticket', args=[order.code]))

        # Outro usuário tentando usar a chave de user_a é bloqueado (anti-IDOR)
        self.client.force_login(self.user_b)
        resp_foreign = self.client.post(
            reverse('payment'),
            {'payment_method': 'pix', 'nome': 'Invasor', 'idempotency_key': idem_key},
            follow=True,
        )
        self.assertContains(resp_foreign, 'Chave de pagamento inválida')
        self.assertEqual(Order.objects.count(), 1)

    def test_cart_updates_and_pag_fim_paths(self):
        self.client.force_login(self.user_a)
        # pag_fim sem pedidos redireciona para home
        resp_no_order = self.client.get(reverse('pag_fim'))
        self.assertRedirects(resp_no_order, reverse('home'))

        # Adiciona item e testa inc, dec, set_type, set_showtime
        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'session_uid': str(self.session.uid), 'inteira_qty': 1, 'meia_qty': 0},
        )
        item = CartItems.objects.get(cart__user=self.user_a)
        self.client.post(reverse('update_cart_item', args=[item.uid]), {'action': 'inc'})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)

        self.client.post(reverse('update_cart_item', args=[item.uid]), {'action': 'dec'})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)

        self.client.post(
            reverse('update_cart_item', args=[item.uid]),
            {'action': 'set_type', 'ticket_type': CartItems.TICKET_MEIA},
        )
        item.refresh_from_db()
        self.assertEqual(item.ticket_type, CartItems.TICKET_MEIA)

        resp_ps = self.client.get(reverse('payment_success'))
        self.assertRedirects(resp_ps, reverse('pag_fim'), fetch_redirect_response=False)


class Phase2ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user_1 = User.objects.create_user('conc_1', 'c1@c.local', 'StrongPass123')
        self.user_2 = User.objects.create_user('conc_2', 'c2@c.local', 'StrongPass123')
        self.cat = MovieCategory.objects.create(category_name='Suspense')
        self.movie = Movie.objects.create(
            category=self.cat,
            movie_name='Concorrência',
            price=30,
            images='https://example.com/c.jpg',
            horario1=time(20, 0),
        )
        self.room = Room.objects.create(name='Sala Concorrência', slug='sala-conc')
        self.session = Session.objects.create(
            movie=self.movie,
            room=self.room,
            session_date=timezone.localdate(),
            start_time=time(20, 0),
        )

    def test_concurrent_seat_hold_allows_only_one_winner(self):
        barrier = threading.Barrier(2)
        results = []
        lock = threading.Lock()

        def worker(user):
            from django.db import close_old_connections

            close_old_connections()
            barrier.wait()
            try:
                acquire_seat_holds(self.session.uid, ['F6'], user=user)
                outcome = ('ok', user.username)
            except SeatConflictError:
                outcome = ('conflict', user.username)
            except Exception as exc:
                outcome = ('error', f'{type(exc).__name__}: {exc}')
            finally:
                close_old_connections()
            with lock:
                results.append(outcome)

        t1 = threading.Thread(target=worker, args=(self.user_1,))
        t2 = threading.Thread(target=worker, args=(self.user_2,))
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        winners = [r for r in results if r[0] == 'ok']
        conflicts = [r for r in results if r[0] == 'conflict']
        self.assertEqual(len(winners), 1, f'Resultados inesperados: {results}')
        self.assertEqual(len(conflicts), 1, f'Resultados inesperados: {results}')
        self.assertEqual(SeatHold.objects.filter(session=self.session, seat_code='F6').count(), 1)


class Phase2SecurityRateLimitAndCSPTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user('sec_user', 'sec@c.local', 'StrongPass123')

    def test_login_rate_limit_and_reset_on_success(self):
        url = reverse('login')
        for _ in range(5):
            r = self.client.post(url, {'username': 'sec_user', 'password': 'wrong'})
            self.assertEqual(r.status_code, 200)

        # 6a tentativa deve retornar HTTP 429 com Retry-After e aviso acessível
        r_blocked = self.client.post(url, {'username': 'sec_user', 'password': 'wrong'})
        self.assertEqual(r_blocked.status_code, 429)
        self.assertIn('Retry-After', r_blocked)
        self.assertContains(r_blocked, 'Limite temporário de tentativas', status_code=429)

        # Limpando cache e fazendo 2 falhas + 1 sucesso -> bucket é resetado
        cache.clear()
        self.client.post(url, {'username': 'sec_user', 'password': 'wrong'})
        r_ok = self.client.post(url, {'username': 'sec_user', 'password': 'StrongPass123'})
        self.assertEqual(r_ok.status_code, 302)

    def test_register_rate_limit_and_ip_xff_extraction(self):
        url = reverse('register')
        for i in range(5):
            r = self.client.post(
                url,
                {
                    'username': f'novo_u_{i}',
                    'email': '',
                    'password': '123',  # falha de validação mas consome bucket
                    'password_confirm': '123',
                },
            )
            self.assertEqual(r.status_code, 200)

        r_429 = self.client.post(
            url,
            {'username': 'novo_u_6', 'password': '123', 'password_confirm': '123'},
        )
        self.assertEqual(r_429.status_code, 429)
        self.assertIn('Retry-After', r_429)

        rf = RequestFactory()
        req = rf.get('/', REMOTE_ADDR='10.0.0.1', HTTP_X_FORWARDED_FOR='203.0.113.9, 10.0.0.1')
        self.assertEqual(get_client_ip(req), '10.0.0.1')
        with override_settings(RATELIMIT_TRUST_X_FORWARDED_FOR=True):
            self.assertEqual(get_client_ip(req), '203.0.113.9')

    def test_security_headers_csp_and_zero_inline_scripts_scan(self):
        resp = self.client.get(reverse('home'))
        csp = resp.get('Content-Security-Policy', '')
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", csp)
        self.assertIn("object-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertEqual(resp.get('X-Content-Type-Options'), 'nosniff')
        self.assertIn('camera=()', resp.get('Permissions-Policy', ''))
        self.assertEqual(resp.get('Referrer-Policy'), 'strict-origin-when-cross-origin')

        # /api/docs/ permite Swagger CDN sem unsafe-inline em script-src
        docs_resp = self.client.get(reverse('api_docs'))
        self.assertEqual(docs_resp.status_code, 200)
        docs_csp = docs_resp.get('Content-Security-Policy', '')
        self.assertIn('https://cdn.jsdelivr.net', docs_csp)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", docs_csp)

        # /admin/ é isento da CSP da aplicação
        admin_resp = self.client.get('/admin/login/')
        self.assertNotIn('Content-Security-Policy', admin_resp)

        # Produção adiciona upgrade-insecure-requests
        with override_settings(NOT_PROD=False):
            prod_resp = self.client.get(reverse('home'))
            self.assertIn('upgrade-insecure-requests', prod_resp.get('Content-Security-Policy', ''))

        # Varredura estática em todos os templates HTML: 0 scripts inline executáveis e 0 on*=
        templates_dir = Path(__file__).resolve().parent / 'templates'
        inline_handler_re = re.compile(r'\son[a-z]+\s*=', re.IGNORECASE)
        inline_script_re = re.compile(
            r'<script(?![^>]*\bsrc=)(?![^>]*type="application/json")', re.IGNORECASE
        )
        violations = []
        for tpl in sorted(templates_dir.glob('*.html')):
            text = tpl.read_text(encoding='utf-8')
            if inline_handler_re.search(text):
                violations.append(f'{tpl.name}: atributo on*= encontrado')
            if inline_script_re.search(text):
                violations.append(f'{tpl.name}: <script> inline executável encontrado')
        self.assertEqual(violations, [], f'Violações de CSP nos templates: {violations}')


class Phase2TicketsPortariaAndAuditTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.staff = User.objects.create_superuser('staff_p', 'sp@c.local', 'StrongPass123')
        self.user = User.objects.create_user('client_p', 'cp@c.local', 'StrongPass123')
        self.cat = MovieCategory.objects.create(category_name='Drama')
        self.movie = Movie.objects.create(
            category=self.cat,
            movie_name='Central do Brasil',
            price=30,
            images='https://example.com/cb.jpg',
            horario1=time(18, 30),
        )
        self.room = Room.objects.create(name='Sala 1', slug='sala-1-portaria')
        self.session = Session.objects.create(
            movie=self.movie,
            room=self.room,
            session_date=timezone.localdate(),
            start_time=time(18, 30),
        )
        self.order = Order.objects.create(
            user=self.user,
            movie=self.movie,
            session=self.session,
            movie_name_snapshot=self.movie.movie_name,
            room_name_snapshot=self.room.name,
            session_date_snapshot=self.session.session_date,
            showtime='18:30',
            seats_summary='D5, D6',
            total_amount=Decimal('60.00'),
            payer_name='Cliente Portaria',
        )

    def test_signed_qr_token_svg_and_ticket_page(self):
        token = build_ticket_token(self.order)
        code, uid_prefix = verify_ticket_token(token)
        self.assertEqual(code, self.order.code)
        self.assertTrue(self.order.uid.hex.startswith(uid_prefix))

        # Extração de URL completa
        full_url = f'https://cinefds.local/validar-ingresso/{token}/'
        self.assertEqual(extract_ticket_token(full_url), token)

        # Token adulterado falha verificação
        with self.assertRaises(BadSignature):
            verify_ticket_token(token + 'TAMPERED')

        # SVG gerado offline sem URLs externas
        svg = render_ticket_qr_svg(full_url)
        self.assertIn('<svg', svg)
        self.assertIn('ticket-qr-svg', svg)
        self.assertNotIn('http://', svg)

        # Página do ingresso exibe QR real com quiet zone e sem onclick
        self.client.force_login(self.user)
        resp = self.client.get(reverse('order_ticket', args=[self.order.code]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'ticket-qr-frame')
        self.assertContains(resp, 'ticket-qr-svg')
        self.assertNotContains(resp, 'onclick=')

    def test_portaria_get_readonly_post_checkin_replay_and_invalid(self):
        self.client.force_login(self.staff)
        token = build_ticket_token(self.order)

        # GET somente leitura não faz check-in
        r_get = self.client.get(reverse('validar_ingresso_token', args=[token]))
        self.assertEqual(r_get.status_code, 200)
        self.assertContains(r_get, 'Ingresso autêntico')
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_checked_in)

        # POST confirma entrada -> 200 + AuditLog
        r_checkin = self.client.post(
            reverse('validar_ingresso'),
            {'token': token, 'action': 'checkin'},
        )
        self.assertEqual(r_checkin.status_code, 200)
        self.assertContains(r_checkin, 'Entrada confirmada')
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_checked_in)
        self.assertEqual(self.order.checked_in_by, self.staff)
        self.assertTrue(
            AuditLog.objects.filter(action='ticket_checkin', entity_id=self.order.code).exists()
        )

        # Replay (2o POST com mesmo token) -> 409 + AuditLog
        r_replay = self.client.post(
            reverse('validar_ingresso'),
            {'token': token, 'action': 'checkin'},
        )
        self.assertEqual(r_replay.status_code, 409)
        self.assertContains(r_replay, 'já utilizado', status_code=409)
        self.assertTrue(
            AuditLog.objects.filter(action='ticket_checkin_replay', entity_id=self.order.code).exists()
        )

        # Token adulterado -> 400 + AuditLog
        r_invalid = self.client.post(
            reverse('validar_ingresso'),
            {'token': 'CFDS-FAKE:assinatura_invalida', 'action': 'checkin'},
        )
        self.assertEqual(r_invalid.status_code, 400)
        self.assertTrue(AuditLog.objects.filter(action='ticket_checkin_invalid').exists())

    def test_admin_crud_audit_logs_and_audit_page(self):
        self.assertEqual(compute_diff({'a': 1, 'b': 2}, {'a': 1, 'b': 3}), {'b': {'old': 2, 'new': 3}})

        self.client.force_login(self.staff)
        # Cria filme
        self.client.post(
            reverse('cadastro_filme'),
            {
                'category': str(self.cat.uid),
                'movie_name': 'Cidade de Deus',
                'price': 34,
                'images': 'https://example.com/cdd.jpg',
                'rating': 5,
                'sinopse': 'Clássico.',
                'duration_minutes': 130,
                'horario1': '19:30',
            },
        )
        created_movie = Movie.objects.get(movie_name='Cidade de Deus')
        self.assertTrue(AuditLog.objects.filter(entity_type='Movie', action='create').exists())

        # Edita filme e verifica diff registrado
        self.client.post(
            reverse('editar_filme', args=[created_movie.uid]),
            {
                'category': str(self.cat.uid),
                'movie_name': 'Cidade de Deus',
                'price': 38,
                'images': 'https://example.com/cdd.jpg',
                'rating': 5,
                'sinopse': 'Clássico.',
                'duration_minutes': 130,
                'horario1': '19:30',
            },
        )
        upd_log = AuditLog.objects.filter(entity_type='Movie', action='update').first()
        self.assertIsNotNone(upd_log)
        self.assertEqual(upd_log.changes['price'], {'old': 34, 'new': 38})

        # Cria e remove gênero + comida
        self.client.post(reverse('adicionar_genero'), {'category_name': 'Terror'})
        # Duplicado deve falhar validação sem criar 2o
        r_dup_cat = self.client.post(reverse('adicionar_genero'), {'category_name': 'terror'})
        self.assertContains(r_dup_cat, 'já está cadastrado')
        cat_terror = MovieCategory.objects.get(category_name='Terror')
        self.client.post(reverse('remover_genero'), {'genero_uid': str(cat_terror.uid)})

        self.client.post(reverse('adicionar_comida'), {'nome': 'Nachos', 'preco': '24.50'})
        comida = Comida.objects.get(nome='Nachos')
        self.client.post(reverse('remover_comida'), {'comida': str(comida.id)})

        # Tela de auditoria com filtros e tabela acessível (scope="col")
        r_audit = self.client.get(
            reverse('auditoria_adm'), {'entity_type': 'Movie', 'action': 'update', 'q': 'Cidade'}
        )
        self.assertEqual(r_audit.status_code, 200)
        self.assertContains(r_audit, '<th scope="col">')
        self.assertContains(r_audit, 'Cidade de Deus')


class Phase2RestApiAndOpenApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.staff = User.objects.create_superuser('api_staff', 'as@c.local', 'StrongPass123')
        self.user_a = User.objects.create_user('api_a', 'aa@c.local', 'StrongPass123')
        self.user_b = User.objects.create_user('api_b', 'ab@c.local', 'StrongPass123')
        self.cat = MovieCategory.objects.create(category_name='Animação')
        self.movie = Movie.objects.create(
            category=self.cat,
            movie_name='O Menino e a Garça',
            price=30,
            images='https://example.com/garca.jpg',
            rating=5,
            sinopse='Studio Ghibli.',
            duration_minutes=124,
            horario1=time(17, 30),
        )
        self.room = Room.objects.create(name='Sala 1', slug='sala-1-api')
        self.session = Session.objects.create(
            movie=self.movie,
            room=self.room,
            session_date=timezone.localdate(),
            start_time=time(17, 30),
        )
        self.order_a = Order.objects.create(
            user=self.user_a,
            movie=self.movie,
            session=self.session,
            movie_name_snapshot=self.movie.movie_name,
            room_name_snapshot=self.room.name,
            showtime='17:30',
            seats_summary='A1',
            payment_method='pix',
            total_amount=Decimal('30.00'),
        )
        self.order_b = Order.objects.create(
            user=self.user_b,
            movie=self.movie,
            session=self.session,
            movie_name_snapshot=self.movie.movie_name,
            room_name_snapshot=self.room.name,
            showtime='17:30',
            seats_summary='A2',
            payment_method='cartao',
            total_amount=Decimal('30.00'),
        )

    def test_api_movies_filters_pagination_and_errors(self):
        r = self.client.get(
            reverse('api_movies'),
            {
                'q': 'Garça',
                'categoria': 'Animação',
                'data': timezone.localdate().isoformat(),
                'ordering': 'price',
                'page': '1',
                'page_size': '10',
            },
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['movie_name'], 'O Menino e a Garça')
        self.assertEqual(len(data['results'][0]['sessions']), 1)

        # Erros de validação (ordering/data/page) e 405
        self.assertEqual(self.client.get(reverse('api_movies'), {'ordering': 'invalido'}).status_code, 400)
        self.assertEqual(self.client.get(reverse('api_movies'), {'data': '2026-99-99'}).status_code, 400)
        self.assertEqual(self.client.get(reverse('api_movies'), {'page': 'abc'}).status_code, 400)
        self.assertEqual(self.client.post(reverse('api_movies')).status_code, 405)

    def test_api_session_seats_and_holds_lifecycle(self):
        seats_url = reverse('api_session_seats', args=[self.session.uid])
        r_seats = self.client.get(seats_url)
        self.assertEqual(r_seats.status_code, 200)
        payload = r_seats.json()
        self.assertEqual(payload['session']['room']['name'], 'Sala 1')
        self.assertEqual(r_seats.get('Cache-Control'), 'no-store')

        # Sessão inexistente -> 404
        r_404 = self.client.get(reverse('api_session_seats', args=[uuid.uuid4()]))
        self.assertEqual(r_404.status_code, 404)

        holds_url = reverse('api_session_holds', args=[self.session.uid])
        # Anônimo -> 401
        r_unauth = self.client.post(holds_url, data=json.dumps({'seats': ['B3']}), content_type='application/json')
        self.assertEqual(r_unauth.status_code, 401)

        # Autenticado -> 201
        self.client.force_login(self.user_a)
        r_bad_json = self.client.post(holds_url, data='{bad', content_type='application/json')
        self.assertEqual(r_bad_json.status_code, 400)

        r_hold = self.client.post(
            holds_url,
            data=json.dumps({'seats': ['B3', 'B4']}),
            content_type='application/json',
        )
        self.assertEqual(r_hold.status_code, 201)
        self.assertEqual(sorted(r_hold.json()['seats']), ['B3', 'B4'])

        # Outro usuário tentando B3 -> 409 Conflict
        self.client.force_login(self.user_b)
        r_conflict = self.client.post(
            holds_url,
            data=json.dumps({'seats': ['B3']}),
            content_type='application/json',
        )
        self.assertEqual(r_conflict.status_code, 409)
        self.assertEqual(r_conflict.json()['error']['code'], 'SEAT_CONFLICT')

        # user_a libera holds com DELETE -> 200
        self.client.force_login(self.user_a)
        r_del = self.client.delete(holds_url)
        self.assertEqual(r_del.status_code, 200)
        self.assertEqual(sorted(r_del.json()['released_seats']), ['B3', 'B4'])

    def test_api_orders_anti_idor_staff_scope_and_openapi(self):
        orders_url = reverse('api_orders')
        # Anônimo -> 401
        self.assertEqual(self.client.get(orders_url).status_code, 401)

        # user_a só enxerga seus pedidos mesmo passando scope=all
        self.client.force_login(self.user_a)
        r_a = self.client.get(orders_url, {'scope': 'all', 'payment_method': 'pix'})
        self.assertEqual(r_a.status_code, 200)
        codes_a = [o['code'] for o in r_a.json()['results']]
        self.assertEqual(codes_a, [self.order_a.code])

        # Filtro inválido session_uid -> 400
        self.assertEqual(self.client.get(orders_url, {'session_uid': 'not-a-uuid'}).status_code, 400)

        # Staff com scope=all vê todos
        self.client.force_login(self.staff)
        r_staff = self.client.get(orders_url, {'scope': 'all'})
        self.assertEqual(r_staff.status_code, 200)
        self.assertEqual(r_staff.json()['count'], 2)

        # OpenAPI schema válido
        r_schema = self.client.get(reverse('api_openapi_schema'))
        self.assertEqual(r_schema.status_code, 200)
        schema = r_schema.json()
        self.assertEqual(schema['openapi'], '3.1.0')
        self.assertIn('/api/v1/filmes/', schema['paths'])
        self.assertIn('/api/v1/sessoes/{session_uid}/holds/', schema['paths'])
        self.assertIn('/api/v1/reservas/', schema['paths'])


class Phase2AuthAndFlowEdgeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_register_and_logout_flow(self):
        resp = self.client.post(
            reverse('register'),
            {
                'username': 'novo_cliente',
                'email': 'novo@cinefds.local',
                'password': 'SenhaForte2026!',
                'password_confirm': 'SenhaForte2026!',
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(User.objects.filter(username='novo_cliente').exists())
        self.assertTrue(resp.wsgi_request.user.is_authenticated)

        resp_logout = self.client.get(reverse('logout'), follow=True)
        self.assertEqual(resp_logout.status_code, 200)
        self.assertFalse(resp_logout.wsgi_request.user.is_authenticated)

    def test_auth_validation_and_password_spraying_rate_limit(self):
        # Register com erros de validação (senhas diferentes, duplicado, vazio)
        User.objects.create_user('existente', 'e@c.local', 'StrongPass123')
        r_empty = self.client.post(
            reverse('register'), {'username': '', 'password': 'abc', 'password_confirm': 'abc'}
        )
        self.assertEqual(r_empty.status_code, 200)
        r_mismatch = self.client.post(
            reverse('register'),
            {'username': 'novo1', 'password': 'StrongPassword1', 'password_confirm': 'Different1'},
        )
        self.assertContains(r_mismatch, 'não coincidem')
        r_dup = self.client.post(
            reverse('register'),
            {'username': 'existente', 'password': 'StrongPassword1', 'password_confirm': 'StrongPassword1'},
        )
        self.assertContains(r_dup, 'já está em uso')

        # Já autenticado redireciona de login e register
        u = User.objects.get(username='existente')
        self.client.force_login(u)
        self.assertRedirects(self.client.get(reverse('login')), reverse('home'))
        self.assertRedirects(self.client.get(reverse('register')), reverse('home'))
        self.client.logout()

        # Password spraying (20 tentativas com usernames diferentes no mesmo IP -> 21a dá 429)
        cache.clear()
        for idx in range(20):
            r = self.client.post(reverse('login'), {'username': f'spray_{idx}', 'password': 'wrong'})
            self.assertEqual(r.status_code, 200)
        r_spray_429 = self.client.post(reverse('login'), {'username': 'spray_final', 'password': 'wrong'})
        self.assertEqual(r_spray_429.status_code, 429)

    def test_scheduling_helpers_and_room_overflow(self):
        cat = MovieCategory.objects.create(category_name='Aventura')
        movie = Movie.objects.create(
            category=cat,
            movie_name='Filme Legacy',
            price=28,
            images='https://example.com/leg.jpg',
            horario1=time(14, 0),
            horario2=time(16, 0),
        )
        default_room = get_default_room()
        self.assertEqual(default_room.slug, 'sala-1')

        # Sincroniza horario1..2
        synced = sync_movie_legacy_showtimes(movie, preferred_room=default_room)
        self.assertEqual(len(synced), 2)

        # Desativa e reativa sessão já existente
        s0 = synced[0]
        s0.is_active = False
        s0.save(update_fields=['is_active'])
        synced2 = sync_movie_legacy_showtimes(movie, preferred_room=default_room)
        self.assertTrue(synced2[0].is_active)

        # Remove horario2 -> deleta sessão sem pedidos; vincula pedido a horario1 -> desativa
        u = User.objects.create_user('sched_u', 'su@c.local', 'StrongPass123')
        Order.objects.create(
            user=u,
            movie=movie,
            session=s0,
            movie_name_snapshot=movie.movie_name,
            showtime='14:00',
            total_amount=Decimal('28.00'),
        )
        movie.horario1 = None
        movie.horario2 = None
        movie.save()
        sync_movie_legacy_showtimes(movie)
        s0.refresh_from_db()
        self.assertFalse(s0.is_active)
        self.assertEqual(Session.objects.filter(movie=movie).count(), 1)

        # Ocupa todas as salas no mesmo horário e força criação de sala auxiliar
        today = timezone.localdate()
        for rm in list(Room.objects.all()):
            Session.objects.get_or_create(
                room=rm,
                session_date=today,
                start_time=time(23, 0),
                defaults={'movie': movie},
            )
        extra_room = get_available_room(today, time(23, 0))
        self.assertTrue(extra_room.slug.startswith('sala-'))

        # resolve_session com horario inválido e sem sessões ativas
        movie_b = Movie.objects.create(
            category=cat,
            movie_name='Sem Sessão',
            price=22,
            images='https://example.com/ss.jpg',
            horario1=time(15, 0),
        )
        resolved = resolve_session(movie_b, showtime_str='invalido', ensure=True)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.time_label, '15:00')

    def test_cart_edge_cases_session_switch_and_checkout_guards(self):
        u1 = User.objects.create_user('edge_u1', 'e1@c.local', 'StrongPass123')
        u2 = User.objects.create_user('edge_u2', 'e2@c.local', 'StrongPass123')
        cat = MovieCategory.objects.create(category_name='Comédia')
        m1 = Movie.objects.create(
            category=cat,
            movie_name='Comédia 1',
            price=26,
            images='https://example.com/m1.jpg',
            horario1=time(17, 0),
            horario2=time(19, 0),
        )
        m2 = Movie.objects.create(
            category=cat,
            movie_name='Comédia 2',
            price=30,
            images='https://example.com/m2.jpg',
            horario1=time(21, 0),
        )
        rm = get_default_room()
        s1 = Session.objects.create(movie=m1, room=rm, session_date=timezone.localdate(), start_time=time(17, 0))
        s2 = Session.objects.create(movie=m1, room=rm, session_date=timezone.localdate(), start_time=time(19, 0))

        self.client.force_login(u1)

        # escolha_acento e payment com carrinho vazio redirecionam para cart
        self.assertRedirects(self.client.get(reverse('escolha_acento')), reverse('cart'))
        self.assertRedirects(self.client.get(reverse('payment')), reverse('cart'))

        # add_cart com 0 ingressos bloqueia
        r_zero = self.client.post(
            reverse('add-cart', args=[m1.uid]),
            {'session_uid': str(s1.uid), 'inteira_qty': 0, 'meia_qty': 0},
        )
        self.assertRedirects(r_zero, reverse('movie_detail', args=[m1.uid]))

        # add_cart via GET (legado) com ticket_type inválido normaliza para inteira
        self.client.get(reverse('add-cart', args=[m1.uid]), {'session_uid': str(s1.uid), 'ticket_type': 'xyz'})
        # Segundo GET no mesmo item incrementa quantidade
        self.client.get(reverse('add-cart', args=[m1.uid]), {'session_uid': str(s1.uid), 'ticket_type': 'inteira'})
        item = CartItems.objects.get(cart__user=u1)
        self.assertEqual(item.quantity, 2)

        # update_cart_item via GET redireciona; set_showtime troca sessão
        self.assertRedirects(self.client.get(reverse('update_cart_item', args=[item.uid])), reverse('cart'))
        self.client.post(
            reverse('update_cart_item', args=[item.uid]),
            {'action': 'set_showtime', 'session_uid': str(s2.uid)},
        )
        item.refresh_from_db()
        self.assertEqual(item.session_id, s2.uid)

        # Adiciona meia e depois funde inteira->meia via set_type
        self.client.post(
            reverse('add-cart', args=[m1.uid]),
            {'session_uid': str(s2.uid), 'inteira_qty': 0, 'meia_qty': 1},
        )
        self.client.post(
            reverse('update_cart_item', args=[item.uid]),
            {'action': 'set_type', 'ticket_type': CartItems.TICKET_MEIA},
        )
        self.assertEqual(CartItems.objects.filter(cart__user=u1).count(), 1)
        merged = CartItems.objects.get(cart__user=u1)
        self.assertEqual(merged.quantity, 3)

        # Troca de filme limpa carrinho anterior
        self.client.post(
            reverse('add-cart', args=[m2.uid]),
            {'showtime': '21:00', 'inteira_qty': 1, 'meia_qty': 0},
        )
        self.assertEqual(CartItems.objects.filter(cart__user=u1).count(), 1)
        cur_item = CartItems.objects.get(cart__user=u1)
        self.assertEqual(cur_item.movie_id, m2.uid)

        # payment sem assentos escolhidos redireciona para escolha_acento
        self.assertRedirects(self.client.get(reverse('payment')), reverse('escolha_acento'))

        # escolha_acento com assento inválido e renderização de assento bloqueado por u2
        s_m2 = cur_item.session
        acquire_seat_holds(s_m2.uid, ['A1'], user=u2)
        r_map = self.client.get(reverse('escolha_acento'))
        self.assertContains(r_map, 'is-locked')

        r_inv_seat = self.client.post(reverse('escolha_acento'), {'selected_seats': 'Z99'}, follow=True)
        self.assertContains(r_inv_seat, 'inválidos')

        # u1 seleciona A2, mas u2 reserva A2 antes do POST /pagamento/ -> SeatConflictError redireciona
        self.client.post(reverse('escolha_acento'), {'selected_seats': 'A2'})
        SeatHold.objects.filter(session=s_m2, seat_code='A2').delete()
        acquire_seat_holds(s_m2.uid, ['A2'], user=u2)
        r_pay_conflict = self.client.post(
            reverse('payment'),
            {'payment_method': 'pix', 'nome': 'Cliente Conflito'},
        )
        self.assertRedirects(r_pay_conflict, reverse('escolha_acento'))

        # Pagamento com método inválido e nome curto
        r_pay_inv = self.client.post(
            reverse('payment'),
            {'payment_method': 'cripto', 'nome': 'AB'},
            follow=True,
        )
        self.assertContains(r_pay_inv, 'forma de pagamento válida')

        # Decrementa até remover e remove_cart_item próprio
        self.client.post(reverse('update_cart_item', args=[cur_item.uid]), {'action': 'dec'})
        self.assertFalse(CartItems.objects.filter(uid=cur_item.uid).exists())

        self.client.post(
            reverse('add-cart', args=[m2.uid]),
            {'showtime': '21:00', 'inteira_qty': 1, 'meia_qty': 0},
        )
        it2 = CartItems.objects.get(cart__user=u1)
        self.client.get(reverse('remove_cart', args=[it2.uid]))
        self.assertFalse(CartItems.objects.filter(uid=it2.uid).exists())

    def test_public_filters_search_rating_and_pag_fim_with_order(self):
        cat = MovieCategory.objects.create(category_name='Documentário')
        m = Movie.objects.create(
            category=cat, movie_name='Doc Teste', price=20, images='https://example.com/d.jpg'
        )
        u = User.objects.create_user('pub_u', 'pu@c.local', 'StrongPass123')

        # Filtros inválidos na home não quebram
        self.assertEqual(self.client.get(reverse('home'), {'categoria': 'bad-uuid', 'data': 'bad-date'}).status_code, 200)
        # Busca vazia
        self.assertEqual(self.client.get(reverse('search_movies'), {'q': ''}).status_code, 200)

        # Avaliação inválida
        self.client.force_login(u)
        r_bad_rate = self.client.post(reverse('rate_movie', args=[m.uid]), {'score': '9'}, follow=True)
        self.assertContains(r_bad_rate, 'entre 1 e 5')
        r_nan_rate = self.client.post(reverse('rate_movie', args=[m.uid]), {'score': 'abc'}, follow=True)
        self.assertContains(r_nan_rate, 'entre 1 e 5')

        # pag_fim com pedido existente renderiza ingresso
        ord_obj = Order.objects.create(
            user=u,
            movie=m,
            movie_name_snapshot=m.movie_name,
            showtime='18:00',
            seats_summary='B1',
            payment_method='pix',
            payer_name='Cliente Doc',
            total_amount=Decimal('20.00'),
        )
        r_fim = self.client.get(reverse('pag_fim'))
        self.assertEqual(r_fim.status_code, 200)
        self.assertContains(r_fim, ord_obj.code)

    def test_portaria_tickets_admin_edge_cases_and_audit_readonly(self):
        staff = User.objects.create_superuser('edge_staff', 'es@c.local', 'StrongPass123')
        u = User.objects.create_user('edge_cust', 'ec@c.local', 'StrongPass123')
        cat = MovieCategory.objects.create(category_name='Musical')
        m = Movie.objects.create(
            category=cat, movie_name='La La Land', price=35, images='https://example.com/lll.jpg'
        )
        ord_obj = Order.objects.create(
            user=u,
            movie=m,
            movie_name_snapshot=m.movie_name,
            showtime='20:00',
            seats_summary='C5',
            payment_method='pix',
            payer_name='Mia',
            total_amount=Decimal('35.00'),
        )

        # tickets.py edge cases
        with self.assertRaises(BadSignature):
            verify_ticket_token('')
        rel_url = build_ticket_validation_url(None, ord_obj)
        self.assertTrue(rel_url.startswith('/validar-ingresso/'))

        # AuditLogAdmin é estritamente somente leitura
        from django.contrib.admin.sites import AdminSite

        adm = AuditLogAdmin(AuditLog, AdminSite())
        rf = RequestFactory()
        req = rf.get('/admin/')
        req.user = staff
        self.assertFalse(adm.has_add_permission(req))
        self.assertFalse(adm.has_change_permission(req))
        self.assertFalse(adm.has_delete_permission(req))

        # Portaria edge cases
        self.client.force_login(staff)
        r_empty_post = self.client.post(reverse('validar_ingresso'), {'token': '', 'action': 'checkin'})
        self.assertEqual(r_empty_post.status_code, 400)

        r_bad_get = self.client.get(reverse('validar_ingresso'), {'token': 'invalido.token'})
        self.assertEqual(r_bad_get.status_code, 400)

        # Token válido de pedido deletado -> 404 em GET e POST
        tok = build_ticket_token(ord_obj)
        ord_obj.delete()
        self.assertEqual(self.client.get(reverse('validar_ingresso_token', args=[tok])).status_code, 404)
        self.assertEqual(
            self.client.post(reverse('validar_ingresso'), {'token': tok, 'action': 'checkin'}).status_code, 404
        )

        # Admin edge cases (POST sem seleção, form inválido, GETs)
        self.assertRedirects(self.client.post(reverse('editar_filme')), reverse('editar_filme'))
        r_inv_edit = self.client.post(reverse('editar_filme', args=[m.uid]), {'movie_name': ''})
        self.assertEqual(r_inv_edit.status_code, 200)
        self.assertContains(r_inv_edit, 'Corrija os campos')
        self.assertEqual(self.client.post(reverse('remover_filme'), {}).status_code, 200)
        self.assertRedirects(self.client.post(reverse('delete_movie_by_name'), {'movie_name': ''}), reverse('remover_filme'))
        self.assertEqual(self.client.get(reverse('delete_movie_by_name')).status_code, 200)

        # Paginação de auditoria (> 25 registros)
        for idx in range(28):
            AuditLog.objects.create(
                actor=staff,
                actor_username=staff.username,
                action='create',
                entity_type='Movie',
                entity_id=str(idx),
                entity_label=f'Filme {idx}',
            )
        r_p2 = self.client.get(reverse('auditoria_adm'), {'page': '2'})
        self.assertEqual(r_p2.status_code, 200)
        self.assertContains(r_p2, 'Página 2')

    def test_api_edge_cases_pagination_and_write_rate_limit(self):
        u = User.objects.create_user('api_edge', 'ae@c.local', 'StrongPass123')
        cat = MovieCategory.objects.create(category_name='Suspense API')
        m1 = Movie.objects.create(category=cat, movie_name='Filme A', price=20, images='https://example.com/a.jpg')
        m2 = Movie.objects.create(category=cat, movie_name='Filme B', price=25, images='https://example.com/b.jpg')
        m3 = Movie.objects.create(category=cat, movie_name='Filme C', price=30, images='https://example.com/c.jpg')
        rm = get_default_room()
        sess = Session.objects.create(movie=m1, room=rm, session_date=timezone.localdate(), start_time=time(18, 0))
        ord_obj = Order.objects.create(
            user=u,
            movie=m1,
            session=sess,
            movie_name_snapshot=m1.movie_name,
            showtime='18:00',
            payment_method='pix',
            payer_name='API Edge',
            total_amount=Decimal('20.00'),
        )

        # Paginação com next e previous + filtro categoria por UUID
        r_p2 = self.client.get(
            reverse('api_movies'), {'categoria': str(cat.uid), 'page': '2', 'page_size': '1'}
        )
        self.assertEqual(r_p2.status_code, 200)
        p2_data = r_p2.json()
        self.assertIsNotNone(p2_data['next'])
        self.assertIsNotNone(p2_data['previous'])

        # page_size=0 -> 400
        self.assertEqual(self.client.get(reverse('api_movies'), {'page_size': '0'}).status_code, 400)
        # 405 em assentos, holds, reservas, openapi
        self.assertEqual(self.client.post(reverse('api_session_seats', args=[sess.uid])).status_code, 405)
        self.assertEqual(self.client.post(reverse('api_openapi_schema')).status_code, 405)

        self.client.force_login(u)
        self.assertEqual(self.client.post(reverse('api_orders')).status_code, 405)
        self.assertEqual(self.client.get(reverse('api_orders'), {'page': '0'}).status_code, 400)
        r_ord_filter = self.client.get(
            reverse('api_orders'), {'code': ord_obj.code, 'session_uid': str(sess.uid)}
        )
        self.assertEqual(r_ord_filter.status_code, 200)
        self.assertEqual(r_ord_filter.json()['count'], 1)

        holds_url = reverse('api_session_holds', args=[sess.uid])
        self.assertEqual(self.client.get(holds_url).status_code, 405)
        self.assertEqual(
            self.client.post(reverse('api_session_holds', args=[uuid.uuid4()]), data='{"seats":["A1"]}', content_type='application/json').status_code,
            404,
        )
        # Payloads inválidos em POST e DELETE
        self.assertEqual(self.client.post(holds_url, data='[]', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(holds_url, data='{"seats":[]}', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(holds_url, data='{"seats":["Z99"]}', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.delete(holds_url, data='{bad', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.delete(holds_url, data='{"seats":"A1"}', content_type='application/json').status_code, 400)

        # POST + DELETE parcial via JSON body
        self.assertEqual(
            self.client.post(holds_url, data='{"seats":["A1","A2"]}', content_type='application/json').status_code,
            201,
        )
        r_del_part = self.client.delete(
            holds_url, data='{"seats":["A1"]}', content_type='application/json'
        )
        self.assertEqual(r_del_part.status_code, 200)
        self.assertEqual(r_del_part.json()['released_seats'], ['A1'])
        self.assertEqual(r_del_part.json()['remaining_seats'], ['A2'])

        # Sessão inativa retorna 409
        sess.is_active = False
        sess.save(update_fields=['is_active'])
        self.assertEqual(
            self.client.post(holds_url, data='{"seats":["A3"]}', content_type='application/json').status_code,
            409,
        )
        sess.is_active = True
        sess.save(update_fields=['is_active'])

        # Rate limit em escrita da API (30 req/min por usuário -> 31a dá 429)
        cache.clear()
        got_429 = False
        for _ in range(32):
            rr = self.client.post(holds_url, data='{"seats":["A3"]}', content_type='application/json')
            if rr.status_code == 429:
                got_429 = True
                self.assertIn('Retry-After', rr)
                break
        self.assertTrue(got_429)

