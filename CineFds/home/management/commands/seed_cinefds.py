from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from home.models import Comida, Coupon, Movie, MovieCategory, Room, Session


SAMPLE_CATEGORIES = [
    'Drama',
    'Ficção Científica',
    'Suspense',
    'Animação',
    'Ação',
    'Comédia',
]

SAMPLE_ROOMS = [
    {'slug': 'sala-1', 'name': 'Sala 1 · Padrão', 'room_type': 'padrao', 'rows': 8, 'cols': 12, 'surcharge': Decimal('0.00')},
    {'slug': 'sala-2', 'name': 'Sala 2 · IMAX', 'room_type': 'imax', 'rows': 8, 'cols': 12, 'surcharge': Decimal('12.00')},
    {'slug': 'sala-3', 'name': 'Sala 3 · VIP', 'room_type': 'vip', 'rows': 6, 'cols': 10, 'surcharge': Decimal('20.00')},
    {'slug': 'sala-4', 'name': 'Sala 4 · 3D', 'room_type': '3d', 'rows': 8, 'cols': 12, 'surcharge': Decimal('6.00')},
]

SAMPLE_MOVIES = [
    {
        'movie_name': 'Ainda Estou Aqui',
        'category': 'Drama',
        'price': 34,
        'rating': 5,
        'duration_minutes': 137,
        'images': 'https://image.tmdb.org/t/p/w500/gZnsMbhCvhzAQlKaVpeFRHYjGyb.jpg',
        'sinopse': (
            'No Rio de Janeiro de 1971, a vida de Eunice Paiva muda abruptamente após '
            'o desaparecimento de seu marido durante a ditadura militar. Ela precisa '
            'reconstruir a rotina da família enquanto luta por memória e justiça.'
        ),
        'room_slug': 'sala-1',
        'horarios': [time(14, 30), time(17, 20), time(20, 10), time(22, 30)],
    },
    {
        'movie_name': 'Duna: Parte Dois',
        'category': 'Ficção Científica',
        'price': 38,
        'rating': 5,
        'duration_minutes': 166,
        'images': 'https://image.tmdb.org/t/p/w500/1pdfLvkbY9ohJlCjQH2CZjjYVvJ.jpg',
        'sinopse': (
            'Paul Atreides se une a Chani e aos Fremen em uma jornada decisiva pelo '
            'deserto de Arrakis, confrontado entre o destino do universo e quem ele ama.'
        ),
        'room_slug': 'sala-2',
        'horarios': [time(15, 0), time(18, 15), time(21, 30), None],
    },
    {
        'movie_name': 'Oppenheimer',
        'category': 'Drama',
        'price': 36,
        'rating': 5,
        'duration_minutes': 180,
        'images': 'https://image.tmdb.org/t/p/w500/c0DCmfC7Et2K3URnIJ4ahJpeXR2.jpg',
        'sinopse': (
            'A trajetória do físico J. Robert Oppenheimer à frente do Projeto Manhattan '
            'e o peso histórico, político e pessoal da criação da bomba atômica.'
        ),
        'room_slug': 'sala-3',
        'horarios': [time(14, 0), time(17, 45), time(21, 15), None],
    },
    {
        'movie_name': 'Divertida Mente 2',
        'category': 'Animação',
        'price': 30,
        'rating': 4,
        'duration_minutes': 96,
        'images': 'https://image.tmdb.org/t/p/w500/vpnVM9B6NMmQpWeZvzLvDESb2QY.jpg',
        'sinopse': (
            'Com a chegada da adolescência de Riley, a sala de controle mental passa por '
            'uma reforma inesperada para abrir espaço a novas emoções lideradas pela Ansiedade.'
        ),
        'room_slug': 'sala-4',
        'horarios': [time(13, 30), time(15, 45), time(18, 0), time(20, 15)],
    },
    {
        'movie_name': 'Parasita',
        'category': 'Suspense',
        'price': 32,
        'rating': 5,
        'duration_minutes': 132,
        'images': 'https://image.tmdb.org/t/p/w500/igw938inb6Fy0YVcwIyxQ7Lu5FO.jpg',
        'sinopse': (
            'A família Kim, desempregada e vivendo em um porão apertado em Seul, '
            'infiltra-se gradualmente na rotina luxuosa dos abastados Park até um encontro inesperado.'
        ),
        'room_slug': 'sala-1',
        'horarios': [time(16, 10), time(19, 0), time(21, 45), None],
    },
    {
        'movie_name': 'Mad Max: Estrada da Fúria',
        'category': 'Ação',
        'price': 34,
        'rating': 5,
        'duration_minutes': 120,
        'images': 'https://image.tmdb.org/t/p/w500/8tZYtuWezp8JbcsvHYO0O46tFbo.jpg',
        'sinopse': (
            'Em um deserto pós-apocalíptico, Max se junta à Imperatriz Furiosa em uma fuga '
            'implacável contra o tirano Immortan Joe e seu exército motorizado.'
        ),
        'room_slug': 'sala-2',
        'horarios': [time(17, 0), time(19, 40), time(22, 10), None],
    },
]

SAMPLE_COMIDAS = [
    {
        'nome': 'Combo CineFDS (Pipoca G + Refri 700ml)',
        'categoria': Comida.CATEGORY_COMBOS,
        'descricao': 'Balde grande de pipoca na manteiga fresca + refrigerante gelado 700ml.',
        'destaque': 'Mais pedido',
        'preco': Decimal('36.90'),
        'imagem_estatica': 'img/bomboniere/combo-cinefds.jpg',
    },
    {
        'nome': 'Combo Casal IMAX',
        'categoria': Comida.CATEGORY_COMBOS,
        'descricao': 'Balde gigante na manteiga + 2 refrigerantes 700ml + bombons artesanais.',
        'destaque': 'Para dividir',
        'preco': Decimal('64.90'),
        'imagem_estatica': 'img/bomboniere/combo-casal.jpg',
    },
    {
        'nome': 'Pipoca Grande na Manteiga',
        'categoria': Comida.CATEGORY_PIPOCAS,
        'descricao': 'Milho estourado na hora com cobertura de manteiga de cinema.',
        'destaque': '',
        'preco': Decimal('24.90'),
        'imagem_estatica': 'img/bomboniere/pipoca-manteiga.jpg',
    },
    {
        'nome': 'Balde Caramelo Especial',
        'categoria': Comida.CATEGORY_PIPOCAS,
        'descricao': 'Pipoca doce artesanal envolvida em caramelo âmbar crocante.',
        'destaque': 'Edição especial',
        'preco': Decimal('29.90'),
        'imagem_estatica': 'img/bomboniere/pipoca-caramelo.jpg',
    },
    {
        'nome': 'Nachos com Cheddar Quente',
        'categoria': Comida.CATEGORY_SALGADOS,
        'descricao': 'Tortilhas crocantes acompanhadas de cheddar cremoso e jalapeños.',
        'destaque': '',
        'preco': Decimal('26.50'),
        'imagem_estatica': 'img/bomboniere/nachos-cheddar.jpg',
    },
    {
        'nome': 'Hot Dog Gourmet',
        'categoria': Comida.CATEGORY_SALGADOS,
        'descricao': 'Pão brioche tostado, salsicha grelhada, batata palha fina e mostarda.',
        'destaque': 'Novidade',
        'preco': Decimal('22.90'),
        'imagem_estatica': 'img/bomboniere/hotdog-gourmet.jpg',
    },
    {
        'nome': 'Refrigerante 700ml',
        'categoria': Comida.CATEGORY_BEBIDAS,
        'descricao': 'Copo grande de máquina servido bem gelado com gelo filtrado.',
        'destaque': '',
        'preco': Decimal('14.90'),
        'imagem_estatica': 'img/bomboniere/refrigerante.jpg',
    },
    {
        'nome': 'Água Mineral 500ml',
        'categoria': Comida.CATEGORY_BEBIDAS,
        'descricao': 'Água mineral sem gás gelada em garrafa de 500ml.',
        'destaque': '',
        'preco': Decimal('7.50'),
        'imagem_estatica': 'img/bomboniere/agua-mineral.jpg',
    },
]

SAMPLE_COUPONS = [
    {
        'code': 'CINE10',
        'description': '10% de desconto em qualquer compra no CineFDS.',
        'discount_percent': 10,
        'discount_fixed': Decimal('0.00'),
        'min_order_amount': Decimal('0.00'),
    },
    {
        'code': 'ESTREIA15',
        'description': '15% de desconto para pedidos a partir de R$ 50,00.',
        'discount_percent': 15,
        'discount_fixed': Decimal('0.00'),
        'min_order_amount': Decimal('50.00'),
    },
]


class Command(BaseCommand):
    help = 'Popula o banco local do CineFDS com usuários, gêneros, salas, filmes, sessões, bomboniere e cupons.'

    def handle(self, *args, **options):
        if not User.objects.filter(username='adm123').exists():
            User.objects.create_superuser('adm123', 'admin@cinefds.local', 'admin123')
            self.stdout.write(self.style.SUCCESS('Superusuário "adm123" criado (senha: admin123).'))

        if not User.objects.filter(username='cliente').exists():
            User.objects.create_user('cliente', 'cliente@cinefds.local', 'cinema123')
            self.stdout.write(self.style.SUCCESS('Usuário "cliente" criado (senha: cinema123).'))

        cat_map = {}
        for name in SAMPLE_CATEGORIES:
            cat, _ = MovieCategory.objects.get_or_create(category_name=name)
            cat_map[name] = cat

        room_map = {}
        surcharge_map = {}
        for rdata in SAMPLE_ROOMS:
            room, _ = Room.objects.get_or_create(
                slug=rdata['slug'],
                defaults={
                    'name': rdata['name'],
                    'room_type': rdata['room_type'],
                    'rows': rdata['rows'],
                    'cols': rdata['cols'],
                    'aisle_after_col': rdata['cols'] // 2,
                    'is_active': True,
                },
            )
            room_map[rdata['slug']] = room
            surcharge_map[rdata['slug']] = rdata['surcharge']

        today = timezone.localdate()
        dates = [today, today + timedelta(days=1), today + timedelta(days=2)]

        created_movies = 0
        created_sessions = 0
        for data in SAMPLE_MOVIES:
            h1, h2, h3, h4 = data['horarios']
            movie, created = Movie.objects.get_or_create(
                movie_name=data['movie_name'],
                defaults={
                    'category': cat_map[data['category']],
                    'price': data['price'],
                    'rating': data['rating'],
                    'duration_minutes': data['duration_minutes'],
                    'images': data['images'],
                    'sinopse': data['sinopse'],
                    'horario1': h1,
                    'horario2': h2,
                    'horario3': h3,
                    'horario4': h4,
                },
            )
            if created:
                created_movies += 1

            room = room_map[data['room_slug']]
            surcharge = surcharge_map[data['room_slug']]
            override_price = (
                (Decimal(movie.price) + surcharge).quantize(Decimal('0.01'))
                if surcharge > Decimal('0.00')
                else None
            )

            for target_date in dates:
                for slot in (h1, h2, h3, h4):
                    if slot is None:
                        continue
                    sess, s_created = Session.objects.get_or_create(
                        room=room,
                        session_date=target_date,
                        start_time=slot,
                        defaults={
                            'movie': movie,
                            'price_override': override_price,
                            'is_active': True,
                        },
                    )
                    if s_created:
                        created_sessions += 1
                    elif override_price is not None and sess.price_override is None and sess.movie_id == movie.uid:
                        sess.price_override = override_price
                        sess.save(update_fields=['price_override'])

        created_foods = 0
        for item in SAMPLE_COMIDAS:
            _, created = Comida.objects.update_or_create(
                nome=item['nome'],
                defaults={
                    'categoria': item['categoria'],
                    'descricao': item['descricao'],
                    'destaque': item['destaque'],
                    'preco': item['preco'],
                    'imagem_estatica': item['imagem_estatica'],
                    'imagem': None,
                },
            )
            if created:
                created_foods += 1

        created_coupons = 0
        for cdata in SAMPLE_COUPONS:
            _, created = Coupon.objects.get_or_create(
                code=cdata['code'],
                defaults={
                    'description': cdata['description'],
                    'discount_percent': cdata['discount_percent'],
                    'discount_fixed': cdata['discount_fixed'],
                    'min_order_amount': cdata['min_order_amount'],
                    'is_active': True,
                },
            )
            if created:
                created_coupons += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed concluído: {len(cat_map)} gêneros, {len(room_map)} salas, '
                f'{created_movies} filmes novos, {created_sessions} sessões novas, '
                f'{created_foods} itens de bomboniere novos, {created_coupons} cupons novos.'
            )
        )
