from datetime import time
from decimal import Decimal
from pathlib import Path
import shutil

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from home.models import Comida, Movie, MovieCategory


SAMPLE_CATEGORIES = [
    'Drama',
    'Ficção Científica',
    'Suspense',
    'Animação',
    'Ação',
    'Comédia',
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
        'horarios': [time(17, 0), time(19, 40), time(22, 10), None],
    },
]

SAMPLE_COMIDAS = [
    {'nome': 'Pipoca Grande na Manteiga', 'preco': Decimal('24.90')},
    {'nome': 'Combo CineFDS (Pipoca G + Refri 700ml)', 'preco': Decimal('36.90')},
    {'nome': 'Nachos com Cheddar Quente', 'preco': Decimal('26.50')},
    {'nome': 'Refrigerante 700ml', 'preco': Decimal('14.90')},
    {'nome': 'Água Mineral 500ml', 'preco': Decimal('7.50')},
    {'nome': 'Balde Caramelo Especial', 'preco': Decimal('29.90')},
]


class Command(BaseCommand):
    help = 'Popula o banco local do CineFDS com usuários, gêneros, filmes e bomboniere.'

    def handle(self, *args, **options):
        # Usuários de desenvolvimento
        if not User.objects.filter(username='adm123').exists():
            User.objects.create_superuser('adm123', 'admin@cinefds.local', 'admin123')
            self.stdout.write(self.style.SUCCESS('Superusuário "adm123" criado (senha: admin123).'))

        if not User.objects.filter(username='cliente').exists():
            User.objects.create_user('cliente', 'cliente@cinefds.local', 'cinema123')
            self.stdout.write(self.style.SUCCESS('Usuário "cliente" criado (senha: cinema123).'))

        # Gêneros
        cat_map = {}
        for name in SAMPLE_CATEGORIES:
            cat, _ = MovieCategory.objects.get_or_create(category_name=name)
            cat_map[name] = cat

        # Filmes
        created_movies = 0
        for data in SAMPLE_MOVIES:
            h1, h2, h3, h4 = data['horarios']
            _, created = Movie.objects.get_or_create(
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

        # Prepara imagem local de pipoca se existir nos assets estáticos
        media_comidas_dir = Path(settings.MEDIA_ROOT) / 'comidas'
        media_comidas_dir.mkdir(parents=True, exist_ok=True)
        demo_popcorn = (
            Path(settings.BASE_DIR) / 'home' / 'static' / 'img' / 'pipoca-demo.jpg'
        )
        popcorn_rel_path = None
        if demo_popcorn.exists():
            target = media_comidas_dir / 'pipoca-cinefds.jpg'
            if not target.exists():
                shutil.copy2(demo_popcorn, target)
            popcorn_rel_path = 'comidas/pipoca-cinefds.jpg'

        # Comidas
        created_foods = 0
        for item in SAMPLE_COMIDAS:
            defaults = {'preco': item['preco']}
            if popcorn_rel_path and 'Pipoca' in item['nome']:
                defaults['imagem'] = popcorn_rel_path
            _, created = Comida.objects.get_or_create(
                nome=item['nome'], defaults=defaults
            )
            if created:
                created_foods += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed concluído: {len(cat_map)} gêneros, {created_movies} filmes novos, {created_foods} itens de bomboniere novos.'
            )
        )
