from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from .models import Movie, MovieCategory, Rating, Comida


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
        fields = ['nome', 'preco', 'imagem']
        labels = {
            'nome': 'Nome do item ou combo',
            'preco': 'Preço (R$)',
            'imagem': 'Foto do produto',
        }
        widgets = {
            'nome': forms.TextInput(
                attrs={'class': 'field-input', 'placeholder': 'Ex.: Combo Pipoca G + Refri'}
            ),
            'preco': forms.NumberInput(
                attrs={'class': 'field-input', 'step': '0.01', 'min': '0.01', 'placeholder': '29.90'}
            ),
            'imagem': forms.ClearableFileInput(attrs={'class': 'field-input'}),
        }


class ProfileForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        label='Nome de usuário',
        widget=forms.TextInput(attrs={'class': 'field-input', 'spellcheck': 'false', 'autocomplete': 'username'}),
    )
    email = forms.EmailField(
        required=False,
        label='E-mail',
        widget=forms.EmailInput(attrs={'class': 'field-input', 'spellcheck': 'false', 'autocomplete': 'email'}),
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
