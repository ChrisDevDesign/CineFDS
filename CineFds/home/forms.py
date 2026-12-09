from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password

from .models import Comida, Coupon, Movie, MovieCategory, Rating, Room, Session


class MovieForm(forms.ModelForm):
    class Meta:
        model = Movie
        fields = [
            'category',
            'movie_name',
            'price',
            'images',
            'rating',
            'sinopse',
            'duration_minutes',
            'horario1',
            'horario2',
            'horario3',
            'horario4',
        ]
        labels = {
            'category': 'Gênero',
            'movie_name': 'Título do filme',
            'price': 'Preço do ingresso inteiro (R$)',
            'images': 'URL do pôster',
            'rating': 'Avaliação (0 a 5)',
            'sinopse': 'Sinopse',
            'duration_minutes': 'Duração (minutos)',
            'horario1': 'Sessão 1',
            'horario2': 'Sessão 2',
            'horario3': 'Sessão 3',
            'horario4': 'Sessão 4',
        }
        widgets = {
            'category': forms.Select(attrs={'class': 'field-input'}),
            'movie_name': forms.TextInput(
                attrs={'class': 'field-input', 'placeholder': 'Ex.: Ainda Estou Aqui'}
            ),
            'price': forms.NumberInput(
                attrs={'class': 'field-input', 'min': 1, 'placeholder': '32'}
            ),
            'images': forms.URLInput(
                attrs={'class': 'field-input', 'placeholder': 'https://…', 'spellcheck': 'false'}
            ),
            'rating': forms.NumberInput(
                attrs={'class': 'field-input', 'min': 0, 'max': 5}
            ),
            'sinopse': forms.Textarea(
                attrs={
                    'class': 'field-input',
                    'rows': 4,
                    'placeholder': 'Resumo breve do filme exibido na programação.',
                }
            ),
            'duration_minutes': forms.NumberInput(
                attrs={'class': 'field-input', 'min': 0, 'placeholder': '120'}
            ),
            'horario1': forms.TimeInput(
                format='%H:%M', attrs={'class': 'field-input', 'type': 'time'}
            ),
            'horario2': forms.TimeInput(
                format='%H:%M', attrs={'class': 'field-input', 'type': 'time'}
            ),
            'horario3': forms.TimeInput(
                format='%H:%M', attrs={'class': 'field-input', 'type': 'time'}
            ),
            'horario4': forms.TimeInput(
                format='%H:%M', attrs={'class': 'field-input', 'type': 'time'}
            ),
        }


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ['name', 'slug', 'room_type', 'rows', 'cols', 'aisle_after_col']
        labels = {
            'name': 'Nome da sala',
            'slug': 'Identificador (slug)',
            'room_type': 'Formato',
            'rows': 'Fileiras',
            'cols': 'Poltronas por fileira',
            'aisle_after_col': 'Corredor após a coluna',
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'field-input', 'placeholder': 'Ex.: Sala 5 · IMAX'}),
            'slug': forms.TextInput(attrs={'class': 'field-input', 'spellcheck': 'false', 'placeholder': 'sala-5'}),
            'room_type': forms.Select(attrs={'class': 'field-input'}),
            'rows': forms.NumberInput(attrs={'class': 'field-input', 'min': 1, 'max': 26}),
            'cols': forms.NumberInput(attrs={'class': 'field-input', 'min': 1, 'max': 24}),
            'aisle_after_col': forms.NumberInput(attrs={'class': 'field-input', 'min': 1, 'max': 23}),
        }


class SessionForm(forms.ModelForm):
    class Meta:
        model = Session
        fields = ['movie', 'room', 'session_date', 'start_time', 'price_override']
        labels = {
            'movie': 'Filme',
            'room': 'Sala',
            'session_date': 'Data da sessão',
            'start_time': 'Horário',
            'price_override': 'Preço diferenciado (opcional, R$)',
        }
        widgets = {
            'movie': forms.Select(attrs={'class': 'field-input'}),
            'room': forms.Select(attrs={'class': 'field-input'}),
            'session_date': forms.DateInput(
                format='%Y-%m-%d', attrs={'class': 'field-input', 'type': 'date'}
            ),
            'start_time': forms.TimeInput(
                format='%H:%M', attrs={'class': 'field-input', 'type': 'time'}
            ),
            'price_override': forms.NumberInput(
                attrs={'class': 'field-input', 'step': '0.01', 'min': '0.01', 'placeholder': 'Herda do filme'}
            ),
        }

    def clean(self):
        cleaned = super().clean()
        room = cleaned.get('room')
        movie = cleaned.get('movie')
        session_date = cleaned.get('session_date')
        start_time = cleaned.get('start_time')
        if not (room and movie and session_date and start_time):
            return cleaned

        # M2: Impede sessões sobrepostas na mesma sala (duração + 15 min de limpeza)
        start_min = start_time.hour * 60 + start_time.minute
        duration = (movie.duration_minutes or 120) + 15
        end_min = start_min + duration

        same_day = (
            Session.objects.select_related('movie')
            .filter(room=room, session_date=session_date, is_active=True)
        )
        if self.instance and self.instance.pk:
            same_day = same_day.exclude(pk=self.instance.pk)

        for other in same_day:
            o_start = other.start_time.hour * 60 + other.start_time.minute
            o_end = o_start + (other.movie.duration_minutes or 120) + 15
            if start_min < o_end and o_start < end_min:
                raise forms.ValidationError(
                    f'Conflito na {room.name}: "{other.movie.movie_name}" já ocupa o horário '
                    f'das {other.time_label} (considere a duração e 15 min de intervalo).'
                )
        return cleaned


class CategoryForm(forms.ModelForm):
    class Meta:
        model = MovieCategory
        fields = ['category_name']
        labels = {'category_name': 'Nome do gênero'}
        widgets = {
            'category_name': forms.TextInput(
                attrs={'class': 'field-input', 'placeholder': 'Ex.: Ficção Científica'}
            )
        }

    def clean_category_name(self):
        name = self.cleaned_data['category_name'].strip()
        if MovieCategory.objects.filter(category_name__iexact=name).exists():
            raise forms.ValidationError('Este gênero já está cadastrado.')
        return name


class RatingForm(forms.ModelForm):
    class Meta:
        model = Rating
        fields = ['score']


class ComidaForm(forms.ModelForm):
    class Meta:
        model = Comida
        fields = ['nome', 'categoria', 'preco', 'descricao', 'destaque', 'imagem']
        labels = {
            'nome': 'Nome do item ou combo',
            'categoria': 'Categoria',
            'preco': 'Preço (R$)',
            'descricao': 'Descrição curta',
            'destaque': 'Selo de destaque (opcional)',
            'imagem': 'Foto do produto',
        }
        widgets = {
            'nome': forms.TextInput(
                attrs={'class': 'field-input', 'placeholder': 'Ex.: Combo Pipoca G + Refri'}
            ),
            'categoria': forms.Select(attrs={'class': 'field-input'}),
            'preco': forms.NumberInput(
                attrs={'class': 'field-input', 'step': '0.01', 'min': '0.01', 'placeholder': '29.90'}
            ),
            'descricao': forms.TextInput(
                attrs={'class': 'field-input', 'placeholder': 'Ex.: Balde grande na manteiga + refrigerante 700ml'}
            ),
            'destaque': forms.TextInput(
                attrs={'class': 'field-input', 'placeholder': 'Ex.: Mais pedido'}
            ),
            'imagem': forms.ClearableFileInput(attrs={'class': 'field-input'}),
        }


class ProfileForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        label='Nome de usuário',
        widget=forms.TextInput(
            attrs={'class': 'field-input', 'spellcheck': 'false', 'autocomplete': 'username'}
        ),
    )
    email = forms.EmailField(
        required=False,
        label='E-mail',
        widget=forms.EmailInput(
            attrs={'class': 'field-input', 'spellcheck': 'false', 'autocomplete': 'email'}
        ),
    )
    password = forms.CharField(
        required=False,
        label='Nova senha (opcional)',
        widget=forms.PasswordInput(
            attrs={'class': 'field-input', 'placeholder': 'Deixe vazio para manter a atual'}
        ),
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if not username:
            raise forms.ValidationError('Informe um nome de usuário.')
        qs = User.objects.filter(username__iexact=username)
        if self.user:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError('Este nome de usuário já está em uso.')
        return username

    def clean_password(self):
        password = self.cleaned_data.get('password', '')
        if password:
            validate_password(password, user=self.user)
        return password
