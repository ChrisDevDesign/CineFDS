from datetime import time
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import (
    Cart,
    CartFoodItem,
    CartItems,
    Comida,
    Movie,
    MovieCategory,
    Order,
    SeatReservation,
)


class CineFDSAuditTests(TestCase):
    def setUp(self):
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

        # Remoção por uid (bug antigo: buscava campo id inexistente)
        resp = self.client.post(
            reverse('remover_filme'),
            {'filme_uid': str(self.movie.uid)},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Movie.objects.filter(uid=self.movie.uid).exists())

        # Remoção por nome inexistente deve reportar erro, não sucesso
        resp_missing = self.client.post(
            reverse('delete_movie_by_name'),
            {'movie_name': 'Filme Inexistente'},
            follow=True,
        )
        self.assertContains(resp_missing, 'não encontrado')

        # Remoção por nome existente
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

        # Carrinho vazio deve renderizar 200 com estado vazio (antes redirecionava com erro)
        resp_empty = self.client.get(reverse('cart'))
        self.assertEqual(resp_empty.status_code, 200)
        self.assertContains(resp_empty, 'Seu carrinho está vazio')

        # Adiciona item para cliente_a
        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '18:00', 'inteira_qty': 1, 'meia_qty': 0},
        )
        item = CartItems.objects.get(cart__user=self.user)

        # cliente_b tenta remover item do cliente_a -> 404 (IDOR corrigido)
        self.client.force_login(self.other_user)
        resp_idor = self.client.get(reverse('remove_cart', args=[item.uid]))
        self.assertEqual(resp_idor.status_code, 404)
        self.assertTrue(CartItems.objects.filter(uid=item.uid).exists())

    def test_full_checkout_meia_seats_foods_and_double_booking_block(self):
        self.client.force_login(self.user)

        # 1 Inteira (R$32) + 1 Meia (R$16) = R$48 e 2 assentos (antes meia virava 0 assentos!)
        resp = self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '20:30', 'inteira_qty': 1, 'meia_qty': 1},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        cart = Cart.objects.get(user=self.user, is_paid=False)
        self.assertEqual(cart.total_tickets, 2)
        self.assertEqual(cart.tickets_subtotal, Decimal('48.00'))

        # Tentar enviar apenas 1 assento quando precisa de 2 deve bloquear
        resp_bad_seats = self.client.post(
            reverse('escolha_acento'),
            {'selected_seats': 'E6'},
            follow=True,
        )
        self.assertContains(resp_bad_seats, 'Selecione exatamente 2 assentos')

        # Selecionar 2 assentos + 1 Pipoca (R$ 19,90)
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

        # Pagamento com cartão incompleto deve falhar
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

        # Pagamento válido via Pix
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

        # Carrinho marcado como pago
        cart.refresh_from_db()
        self.assertTrue(cart.is_paid)

        # Segundo usuário tentando reservar E6 na mesma sessão é bloqueado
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
        # Anônimo redireciona para login
        resp_anon = self.client.get(reverse('usuario'))
        self.assertEqual(resp_anon.status_code, 302)
        self.assertIn('/login/', resp_anon.url)

        self.client.force_login(self.user)

        # Tentar usar username já existente não gera erro 500
        resp_dup = self.client.post(
            reverse('usuario'),
            {'username': 'cliente_b', 'email': 'a@cinefds.local', 'password': ''},
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertContains(resp_dup, 'já está em uso')

        # Alterar senha mantém usuário autenticado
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
        # Skip link, theme-color, aria-current e H1 presentes na home e na home filtrada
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

        # Região aria-live no mapa de assentos
        self.client.force_login(self.user)
        self.client.post(
            reverse('add-cart', args=[self.movie.uid]),
            {'showtime': '18:00', 'inteira_qty': 1, 'meia_qty': 0},
        )
        seat_resp = self.client.get(reverse('escolha_acento'))
        self.assertEqual(seat_resp.status_code, 200)
        self.assertContains(seat_resp, 'aria-live="polite"')
        self.assertContains(seat_resp, 'aria-current="step"')

        # Mensagem de erro usa role="alert"
        self.client.logout()
        bad_login = self.client.post(
            reverse('login'), {'username': 'nao_existe', 'password': 'err'}
        )
        self.assertContains(bad_login, 'role="alert"')

        # CSS não usa transition: all (anti-pattern web-design-guidelines)
        from pathlib import Path
        css_path = Path(__file__).resolve().parent / 'static' / 'css' / 'cinema.css'
        css_text = css_path.read_text(encoding='utf-8')
        self.assertNotIn('transition: all', css_text)
        self.assertIn('scroll-margin-top:', css_text)
        self.assertIn('touch-action: manipulation', css_text)
